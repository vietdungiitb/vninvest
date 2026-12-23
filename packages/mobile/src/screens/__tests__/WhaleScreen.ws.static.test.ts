import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

const whaleScreen = readFileSync(new URL('../WhaleScreen.tsx', import.meta.url), 'utf8');
const realtime = readFileSync(new URL('../../services/realtime.ts', import.meta.url), 'utf8');

describe('WhaleScreen WS wiring (static)', () => {
  it('screen_never_constructs_socket_directly', () => {
    expect(whaleScreen).not.toContain('new WebSocket(');
    expect(whaleScreen).not.toMatch(/[?&]token=/);
  });

  it('new_websocket_only_inside_openRealtimeSocket', () => {
    expect(realtime.match(/new WebSocket\(/g) ?? []).toHaveLength(1);
    expect(realtime).not.toMatch(/[?&]token=/);
  });

  it('init_fetches_ticket_and_failures_schedule_reconnect', () => {
    expect(whaleScreen).toContain('fetchWsTicket(');
    expect(whaleScreen).toContain('attemptRealtimeConnection(');
    expect(whaleScreen).toContain('ws.onclose');
    expect(whaleScreen).toContain('ws.onerror');
    expect(whaleScreen.match(/scheduleReconnect\(/g) ?? []).toHaveLength(4);
    expect(whaleScreen).toContain('retryAttemptRef.current = 0');
  });

  it('generation_guard_and_cleanup_clear_retry_timer', () => {
    expect(whaleScreen).toContain('guard.next()');
    expect(whaleScreen).toContain('guard.invalidate()');
    expect(whaleScreen).toContain('clearTimeout(');
  });

  it('effect_resets_retry_attempt_on_setup', () => {
    // reset happens at effect setup (before token/socket work) so a new stream
    // does not inherit a long backoff from the previous dependency window.
    expect(whaleScreen).toContain('retryAttemptRef.current = 0;');
    expect(whaleScreen.indexOf('retryAttemptRef.current = 0;')).toBeLessThan(
      whaleScreen.indexOf('const initSocket = async () => {'),
    );
  });

  it('ticket_is_never_cached_across_reconnects', () => {
    expect(whaleScreen).not.toMatch(/ticketRef|cachedTicket|lastTicket/i);
    expect(realtime).not.toMatch(/ticketCache|cachedTicket/i);
  });
});
