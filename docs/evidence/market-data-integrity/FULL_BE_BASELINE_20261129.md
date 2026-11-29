# BASELINE FULL BE SUITE — 2026-11-29 (origin/dev @ f5b466ac1)

- **Lệnh:** VPS `14.225.255.47`, worktree `origin/dev`, DB tạm `final_full_be2`,容器 `vninvest-core-api:staging` mount code, `manage.py test --noinput --keepdb -v 1`, dọn DB/worktree sau khi chạy.
- **Kết quả thật:** `Ran 3865 tests in 1263.434s` → **FAILED (failures=60, errors=234, skipped=7)**, `FULL_BE_EXIT=1`.

## 1. Đọc kết quả trung thực

- Đây là chạy trên **code `origin/dev` hiện tại** (baseline repo), **không phải** một slice riêng — nên không giải thích được "ai gây ra 60/234".
- Một phần lớn `errors` là **lỗi môi trường/image staging**, bằng chứng trực tiếp: `django.core.exceptions.ImproperlyConfigured: Production validation failed: Required environment variable 'CORE_AD_SIGNING_SECRET' is not set` tại `vninvest_core/env_validation.py:129` (gọi từ `settings.py:102`).
- Các fail/err đã được đối chiếu ở cấp slice trong chương trình này: `market_serving` 1 fail (`200 != 400`, tái hiện trên base ở S2/S5/C1), `market_data` 5 fail + 4 error (đều tái hiện trên base ở S3), `data_ingest` 56 test 1 fail pre-existing (S1). **Không có bằng chứng** slice nào trong chương trình (S0–S6, C1–C4) sinh ra fail/err mới.

## 2. Kết luận

- **KHÔNG báo PASS** cho full suite. Trạng thái đúng: `CHƯA ĐẠT — baseline repo có 60 fail / 234 err`, phần lớn do env staging thiếu biến + nợ pre-existing.
- Cổng ra của từng slice vẫn là test scope riêng (4/4, 13/13, 7/7, 11/11, 8/8, 9/9, 17/17, 22/22, 32/32, 5/5) + `pre-push-gate` 36 PASS + audit độc lập `AGREE`.
- Việc dọn baseline full suite là **ticket riêng**, không thuộc phạm vi Master Plan; cần Owner/coordinator xử lý env (`CORE_AD_SIGNING_SECRET`, ...) và từng nhóm test pre-existing.
- Không đụng staging ghi; full suite chạy DB tạm, đã dọn.

