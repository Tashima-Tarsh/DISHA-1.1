import { Configuration } from "../generated/disha/src/runtime";
import type { ApiRequest, Json } from "./types";

export const generatedClientConfiguration = new Configuration({ basePath: "" });

const localRoutes: Record<string, string> = {
  "model/readiness": "/api/v1/readiness",
  "model/fixtures": "/api/matches",
};

export function apiUrl(path: string): string {
  const route = import.meta.env.VITE_API_BASE || "/api";
  const routePath = path.split("?")[0];
  if (!import.meta.env.DEV || !localRoutes[routePath]) return `${route}/${path}`;
  const target = localRoutes[routePath];
  const url = new URL(target, window.location.origin);
  const query = path.includes("?") ? path.slice(path.indexOf("?")) : "";
  return url.pathname + query;
}

export async function request(path: string, body?: unknown): Promise<Json> {
  const response = await fetch(apiUrl(path), {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: "omit",
    cache: "no-store",
    signal: AbortSignal.timeout(35000),
  });
  const data = await response.json().catch(() => ({ error: `Non-JSON response (${response.status})` }));
  if (!response.ok) throw new Error(data.error || data.detail || data.message || `Request failed (${response.status})`);
  return data;
}

export const apiRequest: ApiRequest = request;
