# Pepper rotation runbook — CREDENTIAL-HARDENING-0122 (S5b)

> CHƯA CHẠY THỰC TẾ trong slice này. Không in giá trị pepper/token. Mọi lệnh verify theo mẫu an toàn (SET/UNSET + độ dài, grep -c, không echo giá trị).

## Biến (operator set, không hardcode/không echo)
```bash
export ROTATION_START="2026-12-20T14:00:00+07:00"   # ISO8601 có offset ICT, ghi evidence
export STAGING_HTTP_PORT="${STAGING_HTTP_PORT:-8080}" # host ingress
export CORE_API_PORT="${CORE_API_PORT:-8100}"          # port trong container
export THRESHOLD="${WS_AUTH_DAILY_MIN_SUCCESS:-10}"
# PAT_OLD/PAT_NEW: operator cấp qua env/stdin, KHÔNG echo
```

## Thứ tự (bắt buộc)
1. **Deploy code dual-verify trước (env chưa đổi).** Verify code mới:
   ```bash
   docker exec vninvest-core-api python /app/src/manage.py shell -c "from identity_access.models import _pat_peppers; print(len(_pat_peppers()))"
   ```
   Kỳ vọng: `1` trước rotate.
2. **Coordinator commit compose passthrough (B9, deny-list):** thêm `CORE_PAT_PEPPER_PREVIOUS` vào đúng 5 service đang nhận `CORE_PAT_PEPPER` và `WS_ALLOW_QUERY_TOKEN_COMPAT` vào `core-api` (docker-compose.prod.yml) với interpolation rỗng-mặc-định (`:-`), không `:?`.
3. **Set env và recreate TẤT CẢ core service cùng lệnh** (không rolling lẻ):
   - đặt `CORE_PAT_PEPPER_PREVIOUS=<old>` (giá trị pepper hiện tại) và `CORE_PAT_PEPPER=<new>` trong env compose staging.
   - `docker compose --env-file /opt/vninvest/compose.staging.env -f /opt/vninvest/docker-compose.prod.yml -f /opt/vninvest/docker-compose.staging.yml up -d`
4. **Verify env có mặt trong từng container (KHÔNG lộ giá trị):**
   ```bash
   docker compose --env-file /opt/vninvest/compose.staging.env -f /opt/vninvest/docker-compose.prod.yml -f /opt/vninvest/docker-compose.staging.yml config --quiet
   grep -c 'CORE_PAT_PEPPER_PREVIOUS' docker-compose.prod.yml docker-compose.staging.yml || true
   grep -c 'WS_ALLOW_QUERY_TOKEN_COMPAT' docker-compose.prod.yml docker-compose.staging.yml || true
   docker exec vninvest-core-api sh -c 'for v in CORE_PAT_PEPPER CORE_PAT_PEPPER_PREVIOUS WS_ALLOW_QUERY_TOKEN_COMPAT; do val=$(printenv "$v" || true); if [ -n "$val" ]; then echo "$v SET len=${#val}"; else echo "$v UNSET"; fi; done'
   docker exec vninvest-core-api sh -c 'if [ -n "$CORE_PAT_PEPPER" ] && [ -n "$CORE_PAT_PEPPER_PREVIOUS" ] && [ "$CORE_PAT_PEPPER" != "$CORE_PAT_PEPPER_PREVIOUS" ]; then echo DIFFERENT; else echo SAME_OR_MISSING; fi'
   docker exec vninvest-core-api python /app/src/manage.py shell -c "from identity_access.models import _pat_peppers; print(len(_pat_peppers()))"
   ```
   Kỳ vọng: `SET len=...` cho 2 pepper, `DIFFERENT`, count = `2`. **Không** mint PAT mới trước bước này.
5. **Verify PAT cũ mint ticket OK (legacy metric tăng) / PAT mới mint ticket OK (sau khi mint bằng pepper mới, chỉ sau bước 4):**
   ```bash
   # HOST (nginx ingress) - không echo ticket
   curl -s -X POST -H "Authorization: Bearer $PAT_OLD" "http://127.0.0.1:${STAGING_HTTP_PORT:-8080}/core/v1/auth/ws-ticket/" | python3 -c "import json,sys; d=json.load(sys.stdin); print('ticket_len', len(d.get('ticket') or ''))"
   docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:pat:pepper_legacy_verified
   ```
   (Nếu phải gọi API trong container, truyền PAT qua stdin, không `docker exec -e PAT=...`.)
6. **Cửa sổ chờ:** rehash-on-use migrate PAT được dùng (`last_used_at` cập nhật, hash chuyển sang current). Không gỡ PREVIOUS sớm.
7. **Trước khi gỡ PREVIOUS — dormant PAT check (bắt buộc):**
   ```bash
   docker exec -e ROTATION_START="$ROTATION_START" vninvest-core-api python /app/src/manage.py shell -c "import os; from zoneinfo import ZoneInfo; from datetime import datetime, timezone as dt_tz; from django.utils import timezone; from django.db.models import Q; from identity_access.models import CorePATCredential; rs=datetime.fromisoformat(os.environ['ROTATION_START']); rs=rs if rs.tzinfo else rs.replace(tzinfo=ZoneInfo('Asia/Ho_Chi_Minh')); print(CorePATCredential.objects.filter(status__in=['active','rotating'], created_at__lt=rs).filter(Q(expires_at__isnull=True)|Q(expires_at__gt=timezone.now())).filter(Q(last_used_at__isnull=True)|Q(last_used_at__lt=rs)).count())"
   ```
   Kỳ vọng: `0` (hoặc Owner chấp nhận mất PAT dormant và ghi evidence). Query chỉ đọc (không chạy gỡ).
8. **Gỡ `CORE_PAT_PEPPER_PREVIOUS`** (set rỗng/bỏ) + recreate + verify count = 1.

## Rollback
- Compat token: `WS_ALLOW_QUERY_TOKEN_COMPAT=true` + recreate (chỉ ảnh hưởng handshake mới).
- Pepper rollback: khôi phục `CORE_PAT_PEPPER=<old>` + bỏ PREVIOUS + recreate. **Chỉ an toàn trước khi mint PAT mới bằng pepper mới**; nếu đã mint PAT mới thì giữ new as current hoặc re-issue PAT. Ghi rõ trong evidence.

## Lưu ý an toàn
- Không `echo $CORE_PAT_PEPPER`, không `docker compose config | grep <pepper>`, không `env/printenv` trần.
- Lệnh grep có thể `|| true` khi đếm 0 match để an toàn dưới `set -e`.
- Không chạy rotate thật trong slice này.
