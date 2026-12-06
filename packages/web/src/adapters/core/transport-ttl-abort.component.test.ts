/**
 * D-PERF-06 / T-09 — transport TTL cache + AbortSignal isolation.
 *
 * Pin the two safety properties the market TTL relies on:
 *  - a TTL hit does not touch the network, and ttlMs=0 stays uncached;
 *  - an aborted request never enters the cache, and signal-bearing callers
 *    never join the shared in-flight bucket of signal-less callers.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { createCoreTransport } from "./transport.js";

function jsonResponse(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: "OK",
    headers: { get: () => null },
    json: async () => body,
    text: async () => JSON.stringify(body),
  } as unknown as Response;
}

describe("D-PERF-06 transport TTL cache", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    fetchMock = vi.fn(async () => jsonResponse({ value: 1 }));
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
    sessionStorage.clear();
  });

  const transport = () =>
    createCoreTransport({ CORE_API_BASE_URL: "/core/v1" }, {
      getToken: () => null,
      getRefreshToken: () => null,
      setTokens: () => {},
      clearTokens: () => {},
    });

  it("serves a second call from cache when ttlMs > 0", async () => {
    const api = transport();

    const first = await api.coreGet("/ttl/", { ttlMs: 15_000 });
    const second = await api.coreGet("/ttl/", { ttlMs: 15_000 });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(second).toEqual(first);
  });

  it("does not cache by default (ttlMs = 0)", async () => {
    const api = transport();

    await api.coreGet("/no-ttl/");
    await api.coreGet("/no-ttl/");

    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});

describe("D-PERF-06 transport AbortSignal", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    fetchMock = vi.fn(async () => jsonResponse({ value: 1 }));
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
    sessionStorage.clear();
  });

  const transport = () =>
    createCoreTransport({ CORE_API_BASE_URL: "/core/v1" }, {
      getToken: () => null,
      getRefreshToken: () => null,
      setTokens: () => {},
      clearTokens: () => {},
    });

  it("forwards the signal to fetch", async () => {
    const controller = new AbortController();

    await transport().coreGet("/sig/", { signal: controller.signal });

    const [, init] = fetchMock.mock.calls[0];
    expect(init.signal).toBe(controller.signal);
  });

  it("does not share in-flight work between signal and non-signal callers", async () => {
    fetchMock.mockImplementation(() => new Promise(() => {}));
    const api = transport();
    const controller = new AbortController();

    api.coreGet("/inflight/");
    api.coreGet("/inflight/", { signal: controller.signal });

    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("shares in-flight work between callers holding the same signal", async () => {
    fetchMock.mockImplementation(() => new Promise(() => {}));
    const api = transport();
    const controller = new AbortController();

    api.coreGet("/same-signal/", { signal: controller.signal });
    api.coreGet("/same-signal/", { signal: controller.signal });

    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("never caches a request whose signal was aborted", async () => {
    let resolveFetch: (response: Response) => void = () => {};
    fetchMock.mockImplementation(() => new Promise<Response>((resolve) => { resolveFetch = resolve; }));
    const api = transport();
    const controller = new AbortController();

    const abortedCall = api.coreGet("/aborted/", { ttlMs: 15_000, signal: controller.signal });
    controller.abort();
    resolveFetch(jsonResponse({ value: "aborted" }));
    await abortedCall;

    fetchMock.mockImplementation(async () => jsonResponse({ value: "fresh" }));
    const fresh = await api.coreGet("/aborted/", { ttlMs: 15_000 });

    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fresh).toEqual({ value: "fresh" });
  });
});
