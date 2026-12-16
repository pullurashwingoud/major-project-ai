const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export function liveSocketUrl(token: string) {
  const url = new URL(API_URL);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = "/api/ws/live";
  url.search = new URLSearchParams({ token }).toString();
  return url.toString();
}

export type MetricPoint = {
  timestamp: string;
  cpu_percent: number;
  memory_percent: number;
  disk_percent: number;
  network_mbps: number;
  source: string;
};

export type Resource = {
  id: number;
  name: string;
  provider: string;
  region: string;
  cpu_cores: number;
  memory_gb: number;
  disk_gb: number;
  replicas: number;
  metrics: MetricPoint | null;
};

export type Dashboard = {
  mode: string;
  generated_at: string;
  total_resources: number;
  active_instances: number;
  metrics: Record<string, number>;
  timeline: MetricPoint[];
  resources: Resource[];
};

export async function request<T>(path: string, token?: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const response = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail || message;
    } catch { /* keep the status message */ }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export async function signIn(email: string, password: string, register: boolean) {
  if (register) {
    return request<{access_token: string; user: {id: number; email: string}}>("/api/auth/register", undefined, {
      method: "POST", body: JSON.stringify({ email, password })
    });
  }
  const form = new URLSearchParams({ username: email, password });
  return request<{access_token: string; user: {id: number; email: string}}>("/api/auth/login", undefined, {
    method: "POST", body: form
  });
}

export const getDashboard = (token: string) => request<Dashboard>("/api/dashboard", token);
export const getPredictions = (token: string) => request<any>("/api/predictions", token);
export const getAlerts = (token: string) => request<{items: any[]}>("/api/alerts", token);
export const getAnomalies = (token: string) => request<{items: any[]}>("/api/anomalies", token);
export const getOptimization = (token: string) => request<any>("/api/optimization", token);
export const sendChat = (token: string, question: string) =>
  request<{answer: string; mode: string}>("/api/chat", token, { method: "POST", body: JSON.stringify({ question }) });

export const runPrediction = (token: string) => request<any>("/api/predictions/run", token, { method: "POST" });
export const runOptimization = (token: string) => request<any>("/api/optimization/simulate", token, { method: "POST" });


export const createResource = (token: string, payload: {
  name: string; region: string; provider: "simulation" | "google_cloud_monitoring";
  project_id?: string | null; provider_resource_id?: string | null;
}) => request<{id: number; name: string; provider: string}>("/api/resources", token, {
  method: "POST", body: JSON.stringify(payload)
});
