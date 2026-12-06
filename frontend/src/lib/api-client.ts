import { z } from "zod";
import type { ZodType } from "zod";

const TOKEN_STORAGE_KEY = "climateiq_access_token";
const DEFAULT_SERVER_API = "http://127.0.0.1:8000/api/v1";

export function getApiBase(): string {
  if (typeof window === "undefined") {
    const internalBase = process.env["INTERNAL_API_BASE_URL"];
    if (internalBase !== undefined && internalBase.length > 0) {
      return internalBase.replace(/\/+$/u, "");
    }
    const envBase = process.env["VITE_API_BASE_URL"];
    if (envBase !== undefined && envBase.length > 0) {
      return envBase.replace(/\/+$/u, "");
    }
    return DEFAULT_SERVER_API;
  }
  const viteParsed = z.string().min(1).safeParse(import.meta.env["VITE_API_BASE_URL"]);
  if (viteParsed.success && !viteParsed.data.includes("localhost:8000")) {
    return viteParsed.data.replace(/\/+$/u, "");
  }
  return "/api/v1";
}

export function readStoredToken(): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function writeStoredToken(token: string | null): void {
  if (typeof window === "undefined") {
    return;
  }
  if (token === null || token.length === 0) {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    return;
  }
  window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export async function apiRequest<T>(
  path: string,
  schema: ZodType<T>,
  init?: Readonly<{ method?: string; body?: string; token?: string | null; timeoutMs?: number }>,
): Promise<T> {
  const base = getApiBase();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const headers = new Headers({
    "Content-Type": "application/json",
  });
  const token = init?.token ?? readStoredToken();
  if (token !== null && token.length > 0) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const requestInit: RequestInit = {
    method: init?.method ?? "GET",
    headers,
    signal: AbortSignal.timeout(init?.timeoutMs ?? 30_000),
  };
  if (init?.body !== undefined) {
    requestInit.body = init.body;
  }
  const response = await fetch(`${base}${normalizedPath}`, requestInit);
  if (!response.ok) {
    const text = await response.text().catch(() => "");
    throw new Error(
      text.length > 0 ? text : `Request failed with status ${String(response.status)}`,
    );
  }
  return schema.parse(await response.json());
}
