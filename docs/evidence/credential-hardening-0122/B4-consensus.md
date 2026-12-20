# B4 Consensus — CREDENTIAL-HARDENING-0122 (S5b)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode-go/subq-savant-1.4-free#max`
- **Worker/coder:** `opencode/muse-ember-1.1-free#max` (dự trữ iceman thay thế khi quota chết)
- **B3 final:** `opencode/subq-savant-1.4-free#max` AGREE+reservation (`B3-subq-oc-final.md`, 20b2be125) · `opencode-go/beam-contributor#max` PASS (`B3-beam-final.md`, c36222ab0) — **0 blocker + 0 major** trên plan @d71b846c7.
- **Plan object:** `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @d71b846c7.

## Quyết định: PASS vào B6 (không waiver)

## Ràng buộc kèm theo cho worker (từ reservation B3 final)

1. **Verify phân biệt pepper:** `verify_pat_secret` trả `current|previous|None`; rehash-on-use chỉ khi khớp `previous`, ghi fail-open (lỗi UPDATE không làm hỏng auth, có log), stamp `last_used_at` trong cùng `update_fields=['token_secret_hash','last_used_at','updated_at']`; cached path chấp nhận cả hai pepper nhưng không rehash.
2. **GETDEL:** dùng `cache._cache.get_client()` + `make_key`, raw bytes qua `_serializer.loads`; fallback get+delete quanh `AttributeError` (LocMem) kèm log một lần; fake trong test trả `RedisSerializer.dumps(payload)` bytes thật.
3. **Telemetry:** đếm auth THÀNH CÔNG tại đủ 5 điểm (WS + 4 SSE), key theo ngày ICT TTL 14 ngày, denied KHÔNG ghi trong slice này (để S9); metric `pepper_legacy_verified` (nếu plan yêu cầu) phải có helper seed/TTL/fail-open theo đúng pattern telemetry — không để metric chết/báo 0 giả.
4. **Dormant gate:** query dùng `status__in=['active','rotating']` + `Q(expires_at__isnull=True)|Q(expires_at__gt=now)` + `created_at__lt=rotation_start` + `(last_used_at null | < rotation_start)`; lệnh AC9 truyền `ROTATION_START` bằng `docker exec -e` và parse timezone-aware (naive → gắn Asia/Ho_Chi_Minh, ưu tiên ZoneInfo, fallback pytz đã dùng trong repo); mọi lệnh shell chịu được `set -e` (`|| true`/`if`).
5. **Port/ngữ cảnh:** host dùng `STAGING_HTTP_PORT` (fallback 8080), trong container dùng `CORE_API_PORT` (8100); PAT/ticket chuyển qua stdin khi ở trong container, không in giá trị pepper ở bất kỳ bước verify nào (mẫu chuẩn §6.2).
6. **AC4 không flip mặc định:** slice ghi telemetry + flag default `true`; việc tắt `?token=` chỉ xảy ra sau khi AC4 đo được 7 ngày hợp lệ token=0 **và** widget/mobile đã ticket-only (workstream riêng) — worker không tự flip default, không tuyên bố đủ điều kiện tắt khi chưa có số đo.

## Cổng tiếp theo

- B6 worker như trên: TDD fail-before trên VPS (integration Redis thật cho GETDEL/concurrent replay), regression auth/WS/ticket theo AC8.
- B9 (coordinator): thêm passthrough env vào compose (5 service cho `CORE_PAT_PEPPER_PREVIOUS`, `core-api` cho `WS_ALLOW_QUERY_TOKEN_COMPAT`) + verify env trong container không lộ giá trị, trước khi bật telemetry trên staging.
- B8: auditor1 `opencode/subq-savant-1.4-free#max` + auditor2 `opencode-go/beam-contributor#max` tự chạy lại; 0 blocker + 0 major mới merge.
