import { apiClient } from "./client";

export interface ReadinessResponse { status: "ready" | "degraded"; database: "ok" | "unavailable" }

/** Readiness returns 503 with a body when degraded; treat that as data, not an error. */
export async function getReadiness(): Promise<ReadinessResponse> {
  const { data } = await apiClient.get<ReadinessResponse>("/health/ready", {
    validateStatus: (s) => s === 200 || s === 503,
  });
  return data;
}
