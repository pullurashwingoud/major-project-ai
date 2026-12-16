FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt requirements-gcp.txt ./
ARG INSTALL_GCP=false
RUN pip install --no-cache-dir -r requirements.txt && if [ "$INSTALL_GCP" = "true" ]; then pip install --no-cache-dir -r requirements-gcp.txt; fi
COPY app ./app
COPY alembic.ini .
COPY migrations ./migrations
EXPOSE 8080
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
