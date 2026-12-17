# HANDOFF 2026-12-17 — DNSE-MEASURE-0120 (S0)

## (a) Trạng thái đạt được

- PR **#735 merged** vào `dev` = `a0516b4bf`; deploy staging exit 0 verify PASS.
- `provider_metrics.py`: counter Redis `core:1:metrics:provider:{provider}:{domain}:{outcome}:{1m,1h}` (enum đóng + other, TTL không reset, async bounded queue + daemon consumer, fail-open, throttle 60s, kill-switch `PROVIDER_METRICS_ENABLED`).
- Wiring 7 entrypoint adapter (không đổi business logic).
- Benchmark per-request p50/p95 (monotonic), control case đỏ-trên-code-cũ, timeout sample, DNSE leg source thật, `provider_effective/label_valid`, mixed-completion không double-count.
- Evidence: `docs/evidence/dnse-measure-0120/` (gates.md, PROBE_REPORT.md, DNSE_DOCS_SNAPSHOT.md); Ledger Entry 768.
- **AC6 PASS**: Redis sau deploy có `core:1:metrics:provider:VCI:daily:success:1m`=6, TTL=44s.

## (b) Việc dở + lệnh tái hiện

1. **AC4 live probe** (CHƯA CHẠY, ngoài giờ): chạy phiên 18/12 09:00–15:00 ICT: subscriptions_max thật từ WS `auth_success`, quota api_key vs account (header X-RateLimit-*), payload thật các kênh `tick/tick_extra/top_price(qtty)/ohlc/ohlc_closed/foreign/market_index/session`. Lệnh + quy tắc scrub có trong `docs/evidence/dnse-measure-0120/PROBE_REPORT.md`.
2. **Backlog queue ops** (~46k manual_on_demand, ~6-7k eod, ~15k offhours): message cũ thỉnh thoảng được thi hành với cấu hình cũ (đã đóng 1 row mồ côi 34950 ngày 17/12). Mở slice ops riêng để triage/purge có kiểm soát.
3. **vnbroker-side**: `requests.Session()` pooling + capture `X-RateLimit-*`/`Retry-After` (`connector/dnse/core/http_client.py:146`) là slice riêng repo vnbroker.
4. **S1 `PROVIDER-BUDGET-0120`** là slice tiếp theo của lộ trình DNSE-primary.

## (c) Blocker cần Owner

- Không blocker cho S0. Cần quyết: có mở slice ops backlog queue không; có chạy AC4 probe phiên 18/12 không (cần credential DNSE staging + cửa sổ giao dịch).

## (d) Bài học mới

- RED dạng ImportError/KeyError là hợp lệ nhưng chứng minh yếu; B8 đã bắt buộc nâng lên assertion-level cho major. Test "xanh vô điều kiện" (patch seam không bao giờ được gọi) chỉ bị bắt khi auditor tự chạy thật trên VPS.
- Server restart giữa slice: kiểm worktree/commit đã push trước khi lặp việc (đã tiếp tục từ đúng điểm dừng, không làm lại).

## (e) File/branch/worktree còn lại + claim

- Worktree: `D:\Mujoco Projects\wt\dnse-measure-0120` (branch `feat/dnse-measure-0120`) → gỡ sau commit B9 này.
- CAS claim `DNSE-MEASURE-0120` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED VPS | exit 1 (đúng kỳ vọng) | 41 tests / 20 errors (missing module/field) |
| GREEN VPS | exit 0 | 43/43 OK |
| B3 audit | AGREE x2 vòng 2 | |
| B8 audit | vòng 2 NEED_REVISION x2 → vòng 3 muse PASS + subq-go AGREE | 0 blocker, 0 major |
| check-multi-agent / check-experiment-env / normalize-eol / makemigrations --check | exit 0 | |
| Pre-push gate | SKIP có waiver | `SKIP_PRE_PUSH_GATE=1` (L-M07) |
| Deploy + verify staging | exit 0 / PASS | `a0516b4bf` |
| AC6 metric Redis | PASS | `core:1:metrics:provider:VCI:daily:success:1m`=6 TTL 44s |
| AC4 live probe | CHƯA CHẠY | ngoài giờ, lịch 18/12 09:00–15:00 |
