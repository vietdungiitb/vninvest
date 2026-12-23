import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  RealtimeGenerationGuard,
  attemptRealtimeConnection,
  buildRealtimeWebSocketUrl,
  fetchWsTicket,
  nextReconnectDelayMs,
  openRealtimeSocket,
  shouldRetryRealtime,
} from '../realtime';

class FakeWebSocket {
  static urls: string[] = [];

  constructor(url: string) {
    FakeWebSocket.urls.push(url);
  }
}

const asCtor = (ctor: unknown): never => ctor as never;

const ticketOf = (url: string): string =>
  decodeURIComponent(url.split('?ticket=')[1] ?? '');

afterEach(() => {
  FakeWebSocket.urls = [];
  vi.unstubAllGlobals();
});

describe('buildRealtimeWebSocketUrl', () => {
  it('test_url_is_ticket_only', () => {
    const url = buildRealtimeWebSocketUrl('abc123');
    expect(url).toContain('?ticket=abc123');
    expect(url).not.toContain('token=');
  });

  it('test_url_encodes_special_chars', () => {
    const ticket = 'a+b/c=&? %#ok';
    const url = buildRealtimeWebSocketUrl(ticket);
    expect(url.endsWith(`?ticket=${encodeURIComponent(ticket)}`)).toBe(true);
    expect(ticketOf(url)).toBe(ticket);
  });
});

describe('openRealtimeSocket', () => {
  it('test_open_socket_null_never_calls_ctor', () => {
    expect(openRealtimeSocket(null as unknown as string, asCtor(FakeWebSocket))).toBeNull();
    expect(openRealtimeSocket('' as string, asCtor(FakeWebSocket))).toBeNull();
    expect(openRealtimeSocket('   ', asCtor(FakeWebSocket))).toBeNull();
    expect(FakeWebSocket.urls).toHaveLength(0);
  });

  it('test_open_socket_ticket_uses_url', () => {
    const ws = openRealtimeSocket('t+k/=&?', asCtor(FakeWebSocket));
    expect(ws).not.toBeNull();
    expect(FakeWebSocket.urls).toHaveLength(1);
    expect(ticketOf(FakeWebSocket.urls[0])).toBe('t+k/=&?');
  });
});

describe('fetchWsTicket', () => {
  it('test_fetch_ws_ticket_happy_path', async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ ticket: 'T', expiresIn: 60 }),
    }));
    vi.stubGlobal('fetch', fetchMock);

    await expect(fetchWsTicket('ACCESS', 'https://api.test/')).resolves.toBe('T');

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('https://api.test/core/v1/auth/ws-ticket/');
    expect(init.method).toBe('POST');
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer ACCESS');
    expect(init.body).toBe('{}');
  });

  it('test_fetch_ws_ticket_without_abort_controller', async () => {
    const originalAbortController = (globalThis as { AbortController?: unknown }).AbortController;
    (globalThis as { AbortController?: unknown }).AbortController = undefined;
    const fetchMock = vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ ticket: 'T-NO-ABORT', expiresIn: 60 }),
    }));
    vi.stubGlobal('fetch', fetchMock);

    try {
      await expect(fetchWsTicket('ACCESS', 'https://api.test/')).resolves.toBe('T-NO-ABORT');
      const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
      expect((init as { signal?: unknown }).signal).toBeUndefined();
    } finally {
      (globalThis as { AbortController?: unknown }).AbortController = originalAbortController;
    }

    // fetch lỗi vẫn fail-closed null khi không có AbortController
    (globalThis as { AbortController?: unknown }).AbortController = undefined;
    vi.stubGlobal('fetch', vi.fn(async () => { throw new Error('network down'); }));
    try {
      await expect(fetchWsTicket('ACCESS', 'https://api.test/')).resolves.toBeNull();
    } finally {
      (globalThis as { AbortController?: unknown }).AbortController = originalAbortController;
    }
  });

  it('test_fetch_ws_ticket_fail_closed', async () => {
    const noTokenFetch = vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ ticket: 'T' }) }));
    vi.stubGlobal('fetch', noTokenFetch);
    await expect(fetchWsTicket('', 'https://api.test')).resolves.toBeNull();
    await expect(fetchWsTicket(null as unknown as string, 'https://api.test')).resolves.toBeNull();
    expect(noTokenFetch).not.toHaveBeenCalled();

    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 401, json: async () => ({}) })));
    await expect(fetchWsTicket('ACCESS', 'https://api.test')).resolves.toBeNull();

    vi.stubGlobal('fetch', vi.fn(async () => { throw new Error('network down'); }));
    await expect(fetchWsTicket('ACCESS', 'https://api.test')).resolves.toBeNull();

    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ expiresIn: 60 }) })));
    await expect(fetchWsTicket('ACCESS', 'https://api.test')).resolves.toBeNull();

    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ ticket: '' }) })));
    await expect(fetchWsTicket('ACCESS', 'https://api.test')).resolves.toBeNull();

    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ ticket: '   ' }) })));
    await expect(fetchWsTicket('ACCESS', 'https://api.test')).resolves.toBeNull();
  });

  it('test_fetch_ws_ticket_does_not_log_secrets', async () => {
    const logSpy = vi.spyOn(console, 'log').mockImplementation(() => undefined);
    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const errorSpy = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ ticket: 'SECRET-TICKET', expiresIn: 60 }),
    })));

    await fetchWsTicket('SECRET-ACCESS', 'https://api.test');

    const logged = [...logSpy.mock.calls, ...warnSpy.mock.calls, ...errorSpy.mock.calls]
      .map((c) => String(c[0] ?? ''))
      .join(' ');
    expect(logged).not.toContain('SECRET-ACCESS');
    expect(logged).not.toContain('SECRET-TICKET');
    vi.restoreAllMocks();
  });
});

describe('backoff', () => {
  it('test_backoff_grows_and_caps', () => {
    expect([1, 2, 3, 4, 5, 6, 7, 8].map((a) => nextReconnectDelayMs(a)))
      .toEqual([1000, 2000, 4000, 8000, 16000, 30000, 30000, 30000]);
  });

  it('test_backoff_reset_semantics', () => {
    // After onopen the screen resets attempt to 0; the first delay is again the base.
    expect(nextReconnectDelayMs(0)).toBe(1000);
    expect(nextReconnectDelayMs(1)).toBe(1000);
    expect(shouldRetryRealtime({ accessToken: 'x', unmounted: false })).toBe(true);
    expect(shouldRetryRealtime({ accessToken: null, unmounted: false })).toBe(false);
    expect(shouldRetryRealtime({ accessToken: '', unmounted: false })).toBe(false);
    expect(shouldRetryRealtime({ accessToken: 'x', unmounted: true })).toBe(false);
  });
});

describe('generation guard + fresh ticket per attempt', () => {
  it('test_generation_race_late_fetch_opens_no_socket', async () => {
    const guard = new RealtimeGenerationGuard();
    let resolveFetch!: (ticket: string | null) => void;
    const fetchTicket = () => new Promise<string | null>((resolve) => { resolveFetch = resolve; });

    const generation = guard.next();
    const pending = attemptRealtimeConnection({
      guard,
      generation,
      fetchTicket,
      ctor: asCtor(FakeWebSocket),
    });

    // Unmount / superseding reconnect happens while the ticket fetch is in flight.
    guard.invalidate();
    resolveFetch('LATE-TICKET');

    await expect(pending).resolves.toBeNull();
    expect(FakeWebSocket.urls).toHaveLength(0);
  });

  it('test_generation_race_superseded_attempt_opens_no_socket', async () => {
    const guard = new RealtimeGenerationGuard();
    const resolvers: Array<(ticket: string | null) => void> = [];
    const fetchTicket = () => new Promise<string | null>((resolve) => { resolvers.push(resolve); });

    const gen1 = guard.next();
    const first = attemptRealtimeConnection({ guard, generation: gen1, fetchTicket, ctor: asCtor(FakeWebSocket) });
    const gen2 = guard.next();
    const second = attemptRealtimeConnection({ guard, generation: gen2, fetchTicket, ctor: asCtor(FakeWebSocket) });

    resolvers[0]('OLD-TICKET');
    await expect(first).resolves.toBeNull();
    expect(FakeWebSocket.urls).toHaveLength(0);

    resolvers[1]('NEW-TICKET');
    await expect(second).resolves.not.toBeNull();
    expect(FakeWebSocket.urls).toHaveLength(1);
    expect(ticketOf(FakeWebSocket.urls[0])).toBe('NEW-TICKET');
  });

  it('test_reconnect_fetches_fresh_ticket_each_attempt', async () => {
    const guard = new RealtimeGenerationGuard();
    let issued = 0;
    const fetchMock = vi.fn(async () => {
      issued += 1;
      return { ok: true, status: 200, json: async () => ({ ticket: `T${issued}`, expiresIn: 60 }) };
    });
    vi.stubGlobal('fetch', fetchMock);

    const fetchTicket = () => fetchWsTicket('ACCESS', 'https://api.test');
    const first = await attemptRealtimeConnection({
      guard, generation: guard.next(), fetchTicket, ctor: asCtor(FakeWebSocket),
    });
    const second = await attemptRealtimeConnection({
      guard, generation: guard.next(), fetchTicket, ctor: asCtor(FakeWebSocket),
    });

    expect(first).not.toBeNull();
    expect(second).not.toBeNull();
    // Every attempt MUST fetch a new ticket; reusing the previous ticket fails here.
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(FakeWebSocket.urls).toHaveLength(2);
    expect(ticketOf(FakeWebSocket.urls[0])).toBe('T1');
    expect(ticketOf(FakeWebSocket.urls[1])).toBe('T2');
  });
});
