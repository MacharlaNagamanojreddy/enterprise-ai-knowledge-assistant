import axios, { AxiosError } from "axios";
import { env } from "@/lib/env";

const TOKEN_KEY = "lumen.token";

export const tokenStore = {
  get: () => {
    try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
  },
  set: (t: string) => {
    try { localStorage.setItem(TOKEN_KEY, t); } catch { /* storage unavailable */ }
  },
  clear: () => {
    try { localStorage.removeItem(TOKEN_KEY); } catch { /* storage unavailable */ }
  },
};

export const apiClient = axios.create({ baseURL: env.apiBaseUrl, timeout: 120_000 });

apiClient.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// An expired or revoked token anywhere signs the user out once, centrally.
apiClient.interceptors.response.use(
  (res) => res,
  (error: AxiosError) => {
    const url = error.config?.url ?? "";
    if (error.response?.status === 401 && !url.includes("/auth/login")) {
      tokenStore.clear();
      window.dispatchEvent(new Event("lumen:unauthorized"));
    }
    return Promise.reject(error);
  },
);

/**
 * De-duplicate identical GET requests that are already in flight: concurrent callers
 * share one network request and its response. This removes the double fetch React
 * StrictMode causes in development, and real duplicates when two components load the
 * same data at once. Completed requests are not cached, so data is never stale.
 */
const inflight = new Map<string, Promise<unknown>>();
const rawGet = apiClient.get.bind(apiClient);
apiClient.get = ((url: string, config?: Parameters<typeof rawGet>[1]) => {
  if (config?.signal) return rawGet(url, config); // caller manages cancellation itself
  const key = `${url}?${JSON.stringify(config?.params ?? {})}`;
  const existing = inflight.get(key);
  if (existing) return existing;
  const request = rawGet(url, config).finally(() => inflight.delete(key));
  inflight.set(key, request);
  return request;
}) as typeof apiClient.get;

/** Normalizes Axios/FastAPI errors into a readable message. */
export function getErrorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const detail = (error.response?.data as { detail?: unknown } | undefined)?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length) {
      // FastAPI 422: [{loc, msg}]
      const first = detail[0] as { msg?: string; loc?: unknown[] };
      const field = first.loc?.[first.loc.length - 1];
      const msg = (first.msg ?? "Invalid input").replace(/^Value error, /, "");
      return typeof field === "string" && field !== "body" ? `${field}: ${msg}` : msg;
    }
    if (!error.response) return "Cannot reach the server. Check that the backend is running.";
    return `Request failed (${error.response.status})`;
  }
  return error instanceof Error ? error.message : "Unexpected error";
}
