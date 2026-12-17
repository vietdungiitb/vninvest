# HANDOFF 2026-12-17 — CREDENTIAL-SSOT-0121 (S5a)

## (a) Trạng thái đạt được

- PR **#736 merged** vào `dev` = `1fabd02f0`; deploy staging exit 0 verify PASS.
- `identity_access/broker_credentials.py`: resolver SSOT `resolve_dnse_credentials(purpose)` (system -> legacy fallback, fail-closed, WARN throttle, no secret log, no-cache chủ đích).
- `SystemBrokerCredential.get_secrets()` phân biệt chưa-cấu-hình vs lỗi-giải-mã (`CREDENTIAL_DECRYPT_FAILED`, chỉ type lỗi).
- Wire DNSE realtime (purpose `realtime`) + backfill (purpose `backfill`).
- Ops đã chạy: `allowed_purposes = ['backfill','realtime']`; resolver smoke cả 2 purpose trả `system_broker` cùng key.
- Ledger Entry 769; tests `identity_access.tests.test_broker_credentials`.

## (b) Việc dở + lệnh tái hiện

1. Test hồi quy cho nhánh row-thiếu-purpose + throttle (B8 minor): `docker exec -w /app/src vninvest-core-api python manage.py shell -c "from identity_access.broker_credentials import resolve_dnse_credentials; print(resolve_dnse_credentials('realtime'))"` sau khi tạm sửa row (không khuyến khích trên staging) — tốt nhất viết unit test dùng SimpleTestCase với mock.
2. Hệ B rotation overlap key: follow-up (runbook đã ghi quy trình, chưa triển khai).
3. S5b `?token=` + `CORE_PAT_PEPPER` dual-pepper: slice riêng (cần migrate widget `alertStreamClient.ts` trước).

## (c) Blocker cần Owner

- Không blocker. Hệ B chưa có overlap key nếu xoay key sẽ cần maintenance window.

## (d) Bài học mới

- Purpose là *preference* chứ không phải hard gate ở resolver: row thiếu purpose vẫn dùng key chung + WARN throttle, tránh spam/blackout; nhưng ops phải cập nhật `allowed_purposes` để gate nhất quán.
- `get_secrets()` giữ contract dict (return {}) thay vì raise vì caller SOC rotate/masked_preview/test-connection phụ thuộc dict.

## (e) File/branch/worktree còn lại + claim

- Worktree `D:\Mujoco Projects\wt\credential-ssot-0121` (branch `feat/credential-ssot-0121`) → gỡ sau commit B9 này.
- CAS claim `CREDENTIAL-SSOT-0121` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED VPS | exit 1 (đúng kỳ vọng) | 130 tests / 9F+14E |
| Baseline origin/dev | exit 1 | 113 / 6F pre-existing |
| GREEN VPS | exit 1 | 130 / 6F / 0E — đúng 6 pre-existing |
| B3 audit | AGREE x2 | beam R1-R5, subq-go R1-R9 |
| B8 audit | beam PASS + subq-go AGREE | 0 blocker, 0 major |
| manage.py check / makemigrations --check | exit 0 | VPS |
| Pre-push gate | SKIP có waiver | `SKIP_PRE_PUSH_GATE=1` (L-M07) |
| Deploy + verify staging | exit 0 / PASS | `1fabd02f0` |
| Ops allowed_purposes + resolver smoke | PASS | 22:59 ICT |
