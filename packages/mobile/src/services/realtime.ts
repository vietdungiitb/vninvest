import { WS_BASE_URL } from '../runtimeConfig.js';

const normalizeWsBase = (base: string): string => {
  const trimmed = base.trim().replace(/\/$/, '');
  if (trimmed.startsWith('ws://') || trimmed.startsWith('wss://')) {
    return trimmed;
  }
  if (trimmed.startsWith('https://')) {
    return `wss://${trimmed.slice('https://'.length)}`;
  }
  if (trimmed.startsWith('http://')) {
    return `ws://${trimmed.slice('http://'.length)}`;
  }
  return `ws://${trimmed}`;
};

export const buildRealtimeWebSocketUrl = (ticket: string): string => {
  const wsBase = normalizeWsBase(WS_BASE_URL);
  return `${wsBase}/ws/realtime/?ticket=${encodeURIComponent(ticket)}`;
};

// Fail-closed: any missing credential, HTTP error, parse error or timeout yields
// null and the caller must not open a socket. Never logs the token or ticket.
export const fetchWsTicket = async (
  accessToken: string | null | undefined,
  apiBase: string | null | undefined,
): Promise<string | null> => {
  if (!accessToken || !apiBase || typeof globalThis.fetch !== 'function') {
    return null;
  }
  // 15s timeout follows the widget VNInvestClient.fetchWsTicket precedent
  // (mobile had no fetch-timeout precedent of its own).
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    let signal: AbortSignal | undefined;
    if (typeof globalThis.AbortController === 'function') {
      try {
        const controller = new globalThis.AbortController();
        signal = controller.signal;
        timer = setTimeout(() => controller.abort(), 15000);
      } catch {
        // AbortController unavailable/misbehaving: continue without timeout (never throw).
        signal = undefined;
      }
    }
    const response = await globalThis.fetch(`${apiBase.replace(/\/+$/, '')}/core/v1/auth/ws-ticket/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${accessToken}`,
      },
      body: '{}',
      ...(signal ? { signal } : {}),
    });
    if (!response.ok) {
      return null;
    }
    const data = (await response.json()) as Record<string, unknown>;
    const ticket = data.ticket;
    return typeof ticket === 'string' && ticket.trim() !== '' ? ticket : null;
  } catch {
    return null;
  } finally {
    if (timer !== undefined) {
      clearTimeout(timer);
    }
  }
};

export type RealtimeSocketCtor = new (url: string) => WebSocket;

// The ONLY place that constructs a WebSocket. A null/blank ticket never reaches
// the constructor, so no socket is opened without a fresh one-use ticket.
export const openRealtimeSocket = (
  ticket: string | null | undefined,
  ctor?: RealtimeSocketCtor,
): WebSocket | null => {
  if (!ticket || ticket.trim() === '') {
    return null;
  }
  const url = buildRealtimeWebSocketUrl(ticket);
  if (ctor) {
    return new ctor(url);
  }
  return typeof globalThis.WebSocket === 'function' ? new WebSocket(url) : null;
};

export const nextReconnectDelayMs = (attempt: number, baseMs = 1000, capMs = 30000): number =>
  Math.min(capMs, baseMs * 2 ** Math.max(0, attempt - 1));

export const shouldRetryRealtime = ({
  accessToken,
  unmounted,
}: {
  accessToken: string | null | undefined;
  unmounted: boolean;
}): boolean => !unmounted && !!accessToken;

// Monotonic generation: every (re)connect attempt takes a new generation and
// unmount invalidates the current one, so a late fetch/socket result from a
// superseded attempt is dropped instead of opening a second socket.
export class RealtimeGenerationGuard {
  private generation = 0;

  next(): number {
    this.generation += 1;
    return this.generation;
  }

  invalidate(): void {
    this.generation += 1;
  }

  isCurrent(generation: number): boolean {
    return generation === this.generation;
  }
}

export interface RealtimeAttemptDeps {
  guard: Pick<RealtimeGenerationGuard, 'isCurrent'>;
  generation: number;
  fetchTicket: () => Promise<string | null>;
  ctor?: RealtimeSocketCtor;
}

// One connection attempt: fetches a FRESH ticket (never reuses a previous
// attempt's ticket), then drops the result if the generation moved on while
// the fetch was in flight.
export const attemptRealtimeConnection = async ({
  guard,
  generation,
  fetchTicket,
  ctor,
}: RealtimeAttemptDeps): Promise<WebSocket | null> => {
  const ticket = await fetchTicket();
  if (!guard.isCurrent(generation)) {
    return null;
  }
  return openRealtimeSocket(ticket, ctor);
};
