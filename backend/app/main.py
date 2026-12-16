import asyncio
import json
import logging
import re
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field, model_validator
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from .analytics import (
    METRICS, anomalies, build_dashboard, collect_metrics, ensure_resources,
    forecasts, latest_metric, metric_dict, optimization, prune_old_metrics, resource_rows,
    risk_assessments, series_for, sync_alerts,
)
from .config import settings
from .db import Base, SessionLocal, engine, get_db
from .gcp_metrics import collect_google_metrics
from .models import ChatMessage, OptimizationRun, PredictionRun, Resource, User
from .security import create_access_token, hash_password, token_user_id, verify_password

logger = logging.getLogger("cloudmate")
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def current_user(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> User:
    user_id = token_user_id(token)
    user = db.get(User, user_id) if user_id else None
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token")
    return user


class RegisterBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class ResourceBody(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    provider: Literal["simulation", "google_cloud_monitoring"] = "simulation"
    region: str = Field(default="local", max_length=80)
    project_id: str | None = Field(default=None, max_length=160)
    provider_resource_id: str | None = Field(default=None, max_length=160)
    cpu_cores: int = Field(default=2, ge=1, le=256)
    memory_gb: float = Field(default=4, gt=0, le=4096)
    disk_gb: float = Field(default=50, gt=0, le=100000)

    @model_validator(mode="after")
    def validate_provider_config(self):
        if self.provider == "google_cloud_monitoring" and not (self.project_id and self.provider_resource_id):
            raise ValueError("Google Cloud Monitoring resources require project_id and provider_resource_id (GCE instance ID)")
        return self


class ChatBody(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_schema:
        Base.metadata.create_all(bind=engine)
    task = asyncio.create_task(simulation_loop())  # Simulation and configured cloud collectors share this lifecycle.
    yield
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="CloudMate AI API", version="0.1.0", lifespan=lifespan)
origins = [x.strip() for x in settings.cors_origins.split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware, allow_origins=origins, allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)


async def simulation_loop():
    last_cleanup = time.monotonic()
    while True:
        db = SessionLocal()
        try:
            ids = list(db.scalars(select(User.id)))
            if settings.simulation_mode:
                for owner_id in ids:
                    collect_metrics(db, owner_id)
            else:
                collect_google_metrics(db)
            if time.monotonic() - last_cleanup >= 3600:
                prune_old_metrics(db)
                last_cleanup = time.monotonic()
        except Exception:
            logger.exception("Metric collection or retention cycle failed")
            db.rollback()
        finally:
            db.close()
        minimum_delay = 2 if settings.simulation_mode else 60
        await asyncio.sleep(max(minimum_delay, settings.simulation_interval_seconds))

def ensure_initial_data(db: Session, user: User):
    resources = ensure_resources(db, user.id)
    if not any(latest_metric(db, r.id) for r in resources):
        collect_metrics(db, user.id)


@app.get("/health")
def health():
    return {"status": "ok", "mode": "simulation" if settings.simulation_mode else "cloud"}


@app.post("/api/auth/register")
def register(body: RegisterBody, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(email=email, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    ensure_initial_data(db, user)
    return {"access_token": create_access_token(user.id), "token_type": "bearer", "user": {"id": user.id, "email": user.email}}


@app.post("/api/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    ensure_initial_data(db, user)
    return {"access_token": create_access_token(user.id), "token_type": "bearer", "user": {"id": user.id, "email": user.email}}


@app.get("/api/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email}


@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return build_dashboard(db, user.id)


@app.get("/api/resources")
def get_resources(db: Session = Depends(get_db), user: User = Depends(current_user)):
    ensure_initial_data(db, user)
    return build_dashboard(db, user.id)["resources"]


@app.post("/api/resources", status_code=201)
def add_resource(body: ResourceBody, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if body.provider == "google_cloud_monitoring" and settings.simulation_mode:
        raise HTTPException(status_code=409, detail="Set SIMULATION_MODE=false before registering a live Google Cloud resource")
    resource = Resource(owner_id=user.id, name=body.name, region=body.region, project_id=body.project_id, provider_resource_id=body.provider_resource_id, cpu_cores=body.cpu_cores, memory_gb=body.memory_gb, disk_gb=body.disk_gb, provider=body.provider)
    db.add(resource)
    db.commit()
    db.refresh(resource)
    return {"id": resource.id, "name": resource.name, "provider": resource.provider, "region": resource.region, "project_id": resource.project_id, "provider_resource_id": resource.provider_resource_id, "replicas": resource.replicas}


@app.get("/api/resources/{resource_id}/metrics")
def resource_metrics(resource_id: int, limit: int = 120, db: Session = Depends(get_db), user: User = Depends(current_user)):
    resource = db.scalar(select(Resource).where(Resource.id == resource_id, Resource.owner_id == user.id))
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    return [metric_dict(x) for x in series_for(db, resource.id, min(max(limit, 1), 1000))]


@app.get("/api/predictions")
def get_predictions(db: Session = Depends(get_db), user: User = Depends(current_user)):
    ensure_initial_data(db, user)
    result = {"generated_at": datetime.now(timezone.utc).isoformat(), "mode": "simulation" if settings.simulation_mode else "cloud", "horizon_steps": 6, "items": forecasts(db, user.id), "failure_risks": risk_assessments(db, user.id)}
    return result


@app.post("/api/predictions/run")
def save_prediction_run(db: Session = Depends(get_db), user: User = Depends(current_user)):
    ensure_initial_data(db, user)
    result = {"generated_at": datetime.now(timezone.utc).isoformat(), "mode": "simulation" if settings.simulation_mode else "cloud", "horizon_steps": 6, "items": forecasts(db, user.id), "failure_risks": risk_assessments(db, user.id)}
    run = PredictionRun(owner_id=user.id, result=result)
    db.add(run)
    db.commit()
    db.refresh(run)
    return {"run_id": run.id, **result}


@app.get("/api/predictions/history")
def prediction_history(limit: int = 20, db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = list(db.scalars(select(PredictionRun).where(PredictionRun.owner_id == user.id).order_by(desc(PredictionRun.created_at)).limit(min(max(limit, 1), 100))))
    return {"items": [{"id": row.id, "created_at": row.created_at.isoformat(), "result": row.result} for row in rows]}


@app.get("/api/anomalies")
def get_anomalies(db: Session = Depends(get_db), user: User = Depends(current_user)):
    ensure_initial_data(db, user)
    return {"items": anomalies(db, user.id), "method": "isolation_forest_with_robust_fallback"}


@app.get("/api/alerts")
def get_alerts(db: Session = Depends(get_db), user: User = Depends(current_user)):
    ensure_initial_data(db, user)
    return {"items": sync_alerts(db, user.id)}


@app.get("/api/optimization")
def get_optimization(db: Session = Depends(get_db), user: User = Depends(current_user)):
    ensure_initial_data(db, user)
    return optimization(db, user.id)


@app.post("/api/optimization/simulate")
def simulate_optimization(db: Session = Depends(get_db), user: User = Depends(current_user)):
    ensure_initial_data(db, user)
    result = optimization(db, user.id)
    db.add(OptimizationRun(owner_id=user.id, result=result))
    db.commit()
    return result


def assistant_context(db: Session, owner_id: int) -> dict:
    dashboard = build_dashboard(db, owner_id)
    for resource in dashboard.get("resources", []):
        resource.pop("project_id", None)
        resource.pop("provider_resource_id", None)
    return {
        "dashboard": dashboard,
        "risks": risk_assessments(db, owner_id),
        "optimization": optimization(db, owner_id),
    }


async def assistant_answer(question: str, context: dict, history: list[dict]) -> str:
    if settings.openrouter_api_key:
        messages = [
            {"role": "system", "content": "You are CLOUDMATE AI, a friendly cloud operations assistant. Use only the supplied account context for project-specific facts. Never invent metrics, predictions, or completed actions. Explain uncertainty. You may recommend and simulate only; never claim to execute infrastructure changes. If the context lacks a requested value, say so. Context JSON: " + str(context)},
            *history[-8:],
            {"role": "user", "content": question},
        ]
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openrouter_api_key}", "Content-Type": "application/json"},
                    json={"model": settings.openrouter_model, "messages": messages, "temperature": 0.2},
                )
                response.raise_for_status()
                return response.json()["choices"][0]["message"]["content"]
        except Exception:
            return "I couldn't reach the configured assistant model. Your dashboard data is still available; please retry shortly."
    from .analytics import fallback_answer
    return fallback_answer(question, context["dashboard"], context["risks"], context["optimization"])


@app.get("/api/chat/history")
def chat_history(limit: int = 40, db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = list(db.scalars(select(ChatMessage).where(ChatMessage.owner_id == user.id).order_by(ChatMessage.id.desc()).limit(min(max(limit, 1), 100))))
    rows.reverse()
    return {"items": [{"role": row.role, "content": row.content, "created_at": row.created_at.isoformat()} for row in rows]}


@app.post("/api/chat/stream")
async def chat_stream(body: ChatBody, db: Session = Depends(get_db), user: User = Depends(current_user)):
    ensure_initial_data(db, user)
    history_rows = list(db.scalars(select(ChatMessage).where(ChatMessage.owner_id == user.id).order_by(ChatMessage.id.desc()).limit(12)))
    history_rows.reverse()
    history = [{"role": row.role, "content": row.content} for row in history_rows]
    context = assistant_context(db, user.id)

    async def events():
        answer_parts = []
        mode = "openrouter" if settings.openrouter_api_key else "grounded_fallback"
        if settings.openrouter_api_key:
            messages = [
                {"role": "system", "content": "You are CLOUDMATE AI. Use only supplied account context for project-specific facts. Never invent metrics, predictions, or completed actions. Explain uncertainty. Recommendations and simulations only; never claim infrastructure changes. If data is absent, say so. Context JSON: " + json.dumps(context, ensure_ascii=False)},
                *history[-8:],
                {"role": "user", "content": body.question},
            ]
            try:
                async with httpx.AsyncClient(timeout=45) as client:
                    async with client.stream(
                        "POST", "https://openrouter.ai/api/v1/chat/completions",
                        headers={"Authorization": f"Bearer {settings.openrouter_api_key}", "Content-Type": "application/json"},
                        json={"model": settings.openrouter_model, "messages": messages, "temperature": 0.2, "stream": True},
                    ) as response:
                        response.raise_for_status()
                        async for line in response.aiter_lines():
                            if not line.startswith("data:"):
                                continue
                            payload = line[5:].strip()
                            if payload == "[DONE]":
                                break
                            try:
                                token = json.loads(payload).get("choices", [{}])[0].get("delta", {}).get("content", "")
                            except (ValueError, IndexError, AttributeError):
                                token = ""
                            if token:
                                answer_parts.append(token)
                                yield "data: " + json.dumps({"type": "token", "content": token}, ensure_ascii=False) + "\n\n"
            except Exception:
                if not answer_parts:
                    answer_parts.append("I couldn't reach the configured assistant model. Your dashboard data is still available; please retry shortly.")
                    yield "data: " + json.dumps({"type": "token", "content": answer_parts[-1]}) + "\n\n"
                else:
                    tail = "\n\nThe model stream was interrupted; this response may be incomplete."
                    answer_parts.append(tail)
                    yield "data: " + json.dumps({"type": "token", "content": tail}) + "\n\n"
        else:
            from .analytics import fallback_answer
            answer = fallback_answer(body.question, context["dashboard"], context["risks"], context["optimization"])
            for chunk in re.findall(r"\S+\s*", answer):
                answer_parts.append(chunk)
                yield "data: " + json.dumps({"type": "token", "content": chunk}, ensure_ascii=False) + "\n\n"
                await asyncio.sleep(0)
        full_answer = "".join(answer_parts)
        db.add_all([
            ChatMessage(owner_id=user.id, role="user", content=body.question),
            ChatMessage(owner_id=user.id, role="assistant", content=full_answer),
        ])
        db.commit()
        yield "data: " + json.dumps({"type": "done", "mode": mode}) + "\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/chat")
async def chat(body: ChatBody, db: Session = Depends(get_db), user: User = Depends(current_user)):
    ensure_initial_data(db, user)
    history_rows = list(db.scalars(select(ChatMessage).where(ChatMessage.owner_id == user.id).order_by(ChatMessage.id.desc()).limit(12)))
    history_rows.reverse()
    history = [{"role": row.role, "content": row.content} for row in history_rows]
    context = assistant_context(db, user.id)
    answer = await assistant_answer(body.question, context, history)
    db.add_all([ChatMessage(owner_id=user.id, role="user", content=body.question), ChatMessage(owner_id=user.id, role="assistant", content=answer)])
    db.commit()
    return {"answer": answer, "mode": "openrouter" if settings.openrouter_api_key else "grounded_fallback"}


@app.websocket("/api/ws/live")
async def live_socket(socket: WebSocket, token: str):
    user_id = token_user_id(token)
    if not user_id:
        await socket.close(code=4401)
        return
    await socket.accept()
    try:
        while True:
            db = SessionLocal()
            try:
                user = db.get(User, user_id)
                if not user:
                    await socket.close(code=4401)
                    return
                payload = build_dashboard(db, user_id)
                await socket.send_json(payload)
            finally:
                db.close()
            await asyncio.sleep(max(2, settings.simulation_interval_seconds))
    except WebSocketDisconnect:
        return
