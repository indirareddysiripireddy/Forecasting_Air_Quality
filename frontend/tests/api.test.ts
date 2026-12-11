import { afterEach, describe, expect, it, vi } from "vitest";
import {
  allPages,
  ApiError,
  api,
  query,
  request,
  setAccessToken,
} from "../src/lib/api";
afterEach(() => {
  vi.unstubAllGlobals();
  setAccessToken(null);
});
const envelope = (data: unknown, next_cursor: string | null = null) => ({
  data,
  meta: {
    status: "available",
    request_id: "TEST-ONLY",
    generated_at: "2026-01-01T00:00:00Z",
    warnings: [],
    next_cursor,
  },
});
describe("typed API boundary", () => {
  it("coalesces simultaneous public reads but fetches again after completion", async () => {
    const fetch = vi
      .fn()
      .mockImplementation(
        () =>
          new Promise((resolve) =>
            setTimeout(
              () =>
                resolve(
                  new Response(
                    JSON.stringify(envelope({ status: "TEST-ONLY" })),
                  ),
                ),
              5,
            ),
          ),
      );
    vi.stubGlobal("fetch", fetch);
    const [a, b] = await Promise.all([
      request("/health/ready"),
      request("/health/ready"),
    ]);
    expect(a.data).toEqual(b.data);
    expect(fetch).toHaveBeenCalledTimes(1);
    await request("/health/ready");
    expect(fetch).toHaveBeenCalledTimes(2);
  });
  it("keeps explicit cancellation lifetimes independent", async () => {
    const fetch = vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(new Response(JSON.stringify(envelope([])))),
      );
    vi.stubGlobal("fetch", fetch);
    await Promise.all([
      request("/models", { signal: new AbortController().signal }),
      request("/models", { signal: new AbortController().signal }),
    ]);
    expect(fetch).toHaveBeenCalledTimes(2);
  });
  it("does not coalesce writes", async () => {
    const fetch = vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(new Response(JSON.stringify(envelope(null)))),
      );
    vi.stubGlobal("fetch", fetch);
    await Promise.all([
      request("/alerts/evaluate", { method: "POST" }),
      request("/alerts/evaluate", { method: "POST" }),
    ]);
    expect(fetch).toHaveBeenCalledTimes(2);
  });
  it("caches only static map configuration for a bounded minute", async () => {
    const fetch = vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(
          new Response(
            JSON.stringify(
              envelope({ tile_url: "https://example.invalid/TEST-ONLY" }),
            ),
          ),
        ),
      );
    vi.stubGlobal("fetch", fetch);
    const clock = vi.spyOn(Date, "now");
    clock.mockReturnValue(1000);
    try {
      await api.mapConfig();
      await api.mapConfig();
      expect(fetch).toHaveBeenCalledTimes(1);
      clock.mockReturnValue(62000);
      await api.mapConfig();
      expect(fetch).toHaveBeenCalledTimes(2);
    } finally {
      clock.mockRestore();
    }
  });
  it.each([200, 401])(
    "discards late protected responses after an account transition (%s)",
    async (status) => {
      setAccessToken("EXPLICIT-ACCOUNT-A");
      let finish!: (response: Response) => void;
      const fetch = vi.fn().mockImplementation(
        () =>
          new Promise<Response>((resolve) => {
            finish = resolve;
          }),
      );
      vi.stubGlobal("fetch", fetch);
      const pending = request("/users/me");
      setAccessToken("EXPLICIT-ACCOUNT-B");
      finish(
        new Response(JSON.stringify(envelope({ id: "EXPLICIT-ACCOUNT-A" })), {
          status,
        }),
      );
      await expect(pending).rejects.toMatchObject({ code: "SESSION_CHANGED" });
      expect(fetch).toHaveBeenCalledTimes(1);
    },
  );
  it("does not expire a valid refreshed session when the retried resource fails", async () => {
    setAccessToken("EXPLICIT-EXPIRED-ACCOUNT");
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(new Response("{}", { status: 401 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify(
            envelope({
              access_token: "EXPLICIT-RENEWED-ACCOUNT",
              expires_in: 900,
            }),
          ),
        ),
      )
      .mockResolvedValueOnce(new Response("{}", { status: 500 }))
      .mockResolvedValueOnce(
        new Response(JSON.stringify(envelope({ id: "EXPLICIT-ACCOUNT" }))),
      );
    vi.stubGlobal("fetch", fetch);
    await expect(request("/users/me")).rejects.toMatchObject({ status: 500 });
    await request("/users/me");
    expect(
      new Headers(fetch.mock.calls[3][1].headers).get("Authorization"),
    ).toBe("Bearer EXPLICIT-RENEWED-ACCOUNT");
  });
  it("retries a transient safe read and preserves the actual successful response", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(new Response("outage", { status: 503 }))
      .mockResolvedValueOnce(
        new Response(JSON.stringify(envelope({ status: "ready" }))),
      );
    vi.stubGlobal("fetch", fetch);
    expect((await request("/health/ready")).data).toEqual({ status: "ready" });
    expect(fetch).toHaveBeenCalledTimes(2);
  });
  it("does not replay a mutation after a transient failure", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValue(new Response("outage", { status: 503 }));
    vi.stubGlobal("fetch", fetch);
    await expect(
      request("/alerts", { method: "POST", body: "{}" }),
    ).rejects.toMatchObject({ status: 503 });
    expect(fetch).toHaveBeenCalledTimes(1);
  });
  it("respects long rate-limit delays instead of hammering the API", async () => {
    const fetch = vi.fn().mockResolvedValue(
      new Response("rate limited", {
        status: 429,
        headers: { "Retry-After": "60" },
      }),
    );
    vi.stubGlobal("fetch", fetch);
    await expect(request("/models")).rejects.toMatchObject({
      status: 429,
      retryAfter: 60,
    });
    expect(fetch).toHaveBeenCalledTimes(1);
  });
  it("refreshes an expired authenticated request exactly once", async () => {
    setAccessToken("EXPLICIT-EXPIRED-TEST-TOKEN");
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(new Response("{}", { status: 401 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify(
            envelope({
              access_token: "EXPLICIT-REFRESHED-TEST-TOKEN",
              expires_in: 900,
            }),
          ),
        ),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(envelope({ id: "TEST-USER" }))),
      );
    vi.stubGlobal("fetch", fetch);
    expect((await request("/users/me")).data).toEqual({ id: "TEST-USER" });
    expect(fetch).toHaveBeenCalledTimes(3);
    expect(
      new Headers(fetch.mock.calls[2][1].headers).get("Authorization"),
    ).toBe("Bearer EXPLICIT-REFRESHED-TEST-TOKEN");
  });
  it("serializes explicit false and omits undefined query values", () => {
    expect(
      query({ experimental: false, empty: undefined, q: "New Delhi" }),
    ).toBe("experimental=false&q=New+Delhi");
  });
  it("preserves backend unavailable null rather than fabricating data", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify(envelope(null)))),
    );
    expect((await request("/forecast/model")).data).toBeNull();
  });
  it("turns structured failures into useful errors with request identity", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: "FORBIDDEN",
              message: "Administrator access is required",
            },
            request_id: "test-id",
          }),
          { status: 403 },
        ),
      ),
    );
    await expect(request("/admin/training-runs")).rejects.toMatchObject({
      status: 403,
      code: "FORBIDDEN",
      requestId: "test-id",
    });
  });
  it("handles an upstream non-JSON outage", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("Bad gateway", { status: 502 })),
    );
    await expect(request("/health/ready")).rejects.toBeInstanceOf(ApiError);
  });
  it("rejects unexpected success shapes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("{}")));
    await expect(request("/health")).rejects.toMatchObject({
      code: "INVALID_RESPONSE",
    });
  });
  it("uses a memory token, credentials and CSRF protection for writes", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValue(new Response(JSON.stringify(envelope(null))));
    vi.stubGlobal("fetch", fetch);
    setAccessToken("TEST-ONLY-TOKEN");
    await request("/auth/logout", { method: "POST" });
    const init = fetch.mock.calls[0][1] as RequestInit;
    expect(new Headers(init.headers).get("Authorization")).toBe(
      "Bearer TEST-ONLY-TOKEN",
    );
    expect(new Headers(init.headers).get("X-CSRF-Protection")).toBe("1");
    expect(init.credentials).toBe("include");
  });
  it("loads all cursor pages before charting or export", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify(envelope([1], "next"))),
      )
      .mockResolvedValueOnce(new Response(JSON.stringify(envelope([2]))));
    vi.stubGlobal("fetch", fetch);
    expect(
      (await allPages("/air-quality/history", { pollutant: "pm25" })).data,
    ).toEqual([1, 2]);
    expect(fetch.mock.calls[1][0]).toContain("cursor=next");
  });
  it("does not expose a partial history as complete if a page fails", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify(envelope([1], "next"))),
      )
      .mockRejectedValueOnce(new TypeError("network"));
    vi.stubGlobal("fetch", fetch);
    await expect(allPages("/air-quality/history")).rejects.toMatchObject({
      code: "CONNECTION_FAILED",
    });
  });
  it("deduplicates concurrent refresh rotation requests", async () => {
    const fetch = vi
      .fn()
      .mockImplementation(
        () =>
          new Promise((resolve) =>
            setTimeout(
              () =>
                resolve(
                  new Response(
                    JSON.stringify(
                      envelope({ access_token: "TEST", expires_in: 900 }),
                    ),
                  ),
                ),
              5,
            ),
          ),
      );
    vi.stubGlobal("fetch", fetch);
    await Promise.all([api.refresh(), api.refresh()]);
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});
