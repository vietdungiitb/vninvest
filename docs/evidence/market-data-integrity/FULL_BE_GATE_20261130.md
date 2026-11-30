# FULL BE GATE — 2026-11-30 (QĐ-1 / S3)

> NGƯỜI CHẠY: chuyên gia kỹ thuật thay Owner. Không sửa runtime, không đụng staging DB.
> **QUAN TRỌNG:** lần chạy này trên code VPS `1efaa7e00`, **KHÔNG chứa 6 slice S1/S2/S4/S5/S6/S9** (các PR #692–697 chưa merge). Đây là baseline trước deploy, **không phải** validation của code mới.

## 1. Lệnh tái tạo (chạy thật trên VPS `14.225.255.47`)

```bash
cd /opt/vninvest
DB=final_full_be_1130_v2
docker exec vninvest-core-db createdb -U vninvest -O vninvest $DB
docker run -d --name vninvest_fullbe_v2 \
  --network vninvest-staging_vninvest_network \
  -v /opt/vninvest:/opt/vninvest:ro -w /opt/vninvest/packages/core/backend \
  -e CORE_DATABASE_URL="postgresql://vninvest:... @vninvest-core-db:5432/$DB" \
  -e DJANGO_DEBUG=1 -e DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1,testserver,core-api" \
  -e CORE_AD_SIGNING_SECRET="$(grep -oP '^CORE_AD_SIGNING_SECRET=\K.*' compose.staging.env | head -1)" \
  -e REDIS_URL="redis://vninvest-core-redis:6379/3" \
  -e CELERY_BROKER_URL="redis://vninvest-core-redis:6379/3" \
  --entrypoint sh vninvest-core-api:cutover \
  -c 'python manage.py test --noinput --keepdb -v 1 > /tmp/fullbe_v2.log 2>&1; echo $? > /tmp/fullbe_v2.exit'
```

Dọn sau khi đọc: `docker rm -f vninvest_fullbe_v2` + `dropdb final_full_be_1130_v2`.

## 2. Kết quả thật

| Lần | Env | Kết quả | Dùng? |
|---|---|---|---|
| 1 | thiếu `REDIS_URL` | `3888 tests, 63 fail / 234 err`, 1237 dòng Redis retry | **KHÔNG** — lỗi phương pháp chạy của tôi |
| **2** | `REDIS_URL=redis://vninvest-core-redis:6379/3` | **`Ran 3888 tests in 450.607s — FAILED (failures=62, errors=235, skipped=7)`, exit 1**, 1 dòng Redis (mock warning) | **CÓ** |

Baseline `FULL_BE_BASELINE_20261129.md:4` tại `f5b466ac1`: `3865 tests, 60 fail / 234 err`.
Hiện tại `1efaa7e00`: `3888 tests, 62 fail / 235 err` ⇒ +23 test, +2 fail, +1 err.

## 3. Phân loại A/B/C (QĐ-1)

| Nhóm | Số | Bằng chứng | Kết luận |
|---|---|---|---|
| **A = env** | đã xử lý | `CORE_AD_SIGNING_SECRET` set (0 dòng `ImproperlyConfigured` trong log) · `REDIS_URL` đúng (1237 → 1 dòng) | env staging OK; lỗi lần 1 là của lần chạy, không phải repo |
| **B = pre-existing** | 62 fail + 235 err | grep `^(FAIL\|ERROR):` → **0** hit khớp `cvd\|coverage\|reconcil\|session_fact\|ohlcv\|bars\|pat_tenant\|beat\|crontab\|atc`. Các nhóm lớn: `user_workspace` watchlist/ledger guard, `market_data`, OpenAPI route count, `test_utc_only_on_django_timezone` (37≠21) | Thuộc code drift giữa `f5b466ac1` và `1efaa7e00` + nợ cũ; **không phải regression từ slice** |
| **C = regression mới** | **0** | VPS code `1efaa7e00` **không chứa** commit `e3fa4a3ef`/`84ba8b2f1`/`2d71b14f2`/`49a732f88`/`e3649763a`/S9 — kiểm `git log --oneline -1` trên VPS | Không thể có regression từ 6 slice trong lần chạy này |

Lệnh kiểm chứng: `grep -E '^(FAIL|ERROR):' /tmp/fullbe_v2.log | grep -iE 'cvd|coverage|reconcil|session_fact|ohlcv|bars|pat_tenant|beat|crontab|atc'` → rỗng.

## 4. Quyết định (thay Owner — QĐ-1)

**Cấp waiver kỹ thuật có điều kiện**: **C=0** ⇒ thỏa điều kiện redeploy của QĐ-1. Tuy nhiên:

1. **Chưa redeploy ngay** — PR #692–697 chưa merge. Phải merge trước, rồi deploy staging, rồi **chạy lại full BE trên code đã deploy** (lần này mới là validation thật của 6 slice).
2. Waiver này chỉ miễn nhóm **A/B** cho lần chạy baseline. **Không** miễn regression xuất hiện sau merge. Nếu sau merge C'>0 ⇒ dừng, revert PR gây lỗi.
3. `test_utc_only_on_django_timezone` (37≠21) cần ticket riêng: đây là test tự vệ ("classifier stopped finding cases") — **không tự sửa** trong đợt này.
4. Baseline 60→62 fail / 234→235 err phải được ghi là **drift giữa 2 commit**, không phải do slice. Không được báo "xanh".

## 5. CHƯA CHẠY
- Full BE trên code **đã merge 6 PR** (bắt buộc sau deploy).
- Các slice staging probe (S1 flag, S2 SQL 3 nhánh, S4 beat thật, S5 E2E PAT).
- Không đụng staging DB; container/DB tạm sẽ dọn.

## 6. Cổng ra của tôi cho S3
- [x] Chạy full suite thật với env đúng + lệnh tái tạo
- [x] Phân loại A/B/C, C=0
- [ ] Sau merge + deploy: chạy lại, C'=0 mới coi redeploy thành công

Claim S3 giữ `in-progress` tới khi xong mục 6.
