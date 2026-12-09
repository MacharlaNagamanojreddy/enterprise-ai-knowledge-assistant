import { afterEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "@/api/client";

describe("in-flight GET de-duplication", () => {
  afterEach(() => vi.restoreAllMocks());

  it("shares one request between concurrent identical GETs, then fetches fresh", async () => {
    const adapter = vi.fn(async (config) => ({ data: { url: config.url }, status: 200, statusText: "OK", headers: {}, config }));
    apiClient.defaults.adapter = adapter;

    const [a, b] = await Promise.all([apiClient.get("/dashboard"), apiClient.get("/dashboard")]);
    expect(adapter).toHaveBeenCalledTimes(1);
    expect(a.data).toEqual(b.data);

    await apiClient.get("/dashboard"); // after completion: a new request, never stale
    expect(adapter).toHaveBeenCalledTimes(2);
  });

  it("keeps requests with different params separate", async () => {
    const adapter = vi.fn(async (config) => ({ data: config.params, status: 200, statusText: "OK", headers: {}, config }));
    apiClient.defaults.adapter = adapter;
    await Promise.all([
      apiClient.get("/documents", { params: { status_filter: "ready" } }),
      apiClient.get("/documents", { params: { status_filter: "failed" } }),
    ]);
    expect(adapter).toHaveBeenCalledTimes(2);
  });
});
