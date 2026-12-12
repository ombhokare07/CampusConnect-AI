import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiRequest, setStoredToken } from "@/lib/api";

describe("apiRequest", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("adds a persisted bearer token", async () => {
    setStoredToken("test-token");
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await apiRequest<{ ok: boolean }>("/announcements");

    expect(fetchMock.mock.calls[0][1]?.headers).toBeInstanceOf(Headers);
    expect((fetchMock.mock.calls[0][1]?.headers as Headers).get("Authorization")).toBe(
      "Bearer test-token",
    );
  });

  it("throws ApiError and emits unauthorized event for 401", async () => {
    const unauthorized = vi.fn();
    window.addEventListener("campusconnect:unauthorized", unauthorized);
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Token expired" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await expect(apiRequest("/protected")).rejects.toMatchObject({
      status: 401,
      message: "Token expired",
    });
    expect(unauthorized).toHaveBeenCalledOnce();
  });
});
