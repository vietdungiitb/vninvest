# BL-04 — Backup/Restore vận hành (PostgreSQL)

## Lịch (prod host, cron)
`0 2 * * * root bash /opt/vninvest/infra/backup/pg-backup.sh >> /var/log/pg-backup.log 2>&1`
(gọi qua `bash` để không phụ thuộc exec-bit khi deploy; file cron: `/etc/cron.d/vninvest-backup`, kèm newline cuối.)
Env nằm trong `infra/backup/backup.env` trên VPS (mode `0600`, **không vào Git**): `BACKUP_DIR=/opt/vninvest/backups`, `DB_CONTAINER=vninvest-core-db`, `PGDATABASE=vninvest_core`, `PGUSER=vninvest`, `RETENTION_DAYS=7` (local), tùy chọn `ALERT_WEBHOOK`.
Script: `pg-backup.sh` (`pg_dump -Fc` qua `docker exec` vào container DB, `sha256`, kiểm tra TOC bằng `pg_restore -l`, đẩy off-site Cloudflare R2 `vninvest-r2:vninvest-backups/vninvest_core/<ts>/` bằng `rclone copy` + `check` với `--retries 3`. **Trên R2 chỉ giữ bản mới nhất** (`OFFSITE_KEEP_VERSIONS=1`: xoá mọi bản cũ sau khi bản mới `check` khớp) vì Owner dùng gói free 10GB và dump ~1,1GB/bản — giữ nhiều ngày sẽ vượt gói; local giữ 7 bản mới nhất vì dung lượng; mọi bước fail đều `exit 1` + bắn `ALERT_WEBHOOK` nếu có).

## Restore drill (đã chạy trên dev 2026-09-24 — data-plane PASS)
1. `pg_dump … -Fc -f drill.dump` → 151MB / 232s (dev DB).
2. `CREATE DATABASE restore_drill` + `pg_restore --no-owner` → 142s.
3. Verify: `django_migrations` 142 = nguồn 142; `auth_user` 4 rows đọc được.
4. Dọn: `DROP DATABASE restore_drill`, xóa dump.
5. RTO data-plane (dev): ~6.2 phút (dump 232s + restore 142s). RPO policy: ≤24h (cron hàng ngày).

## Drill 2026-12-21 (prod) — data-plane PASS
Chạy tay `pg-backup.sh` + restore từ bản trên R2 vào DB tạm `backup_drill`: dump 1,1GB/403s, TOC 154 bảng,
`rclone check` 0 differences, restore 156=156 bảng + 202=202 migration. Chi tiết: `docs/evidence/audit-bl/BL-04/drill-20261221.md`.
Retention local đã hạ 30→7 bản vì dump ~1,1GB (đĩa VPS trống ~21GB); off-site khi drill 09:45 còn giữ 30 ngày, đến 10:23 cùng ngày Owner chốt gói free nên đã đổi sang **chỉ giữ bản mới nhất trên R2** (xem mục Lịch). Fail drill webhook + app-plane drill vẫn nợ (xem file drill).

## Còn lại cho prod drill (cần outage window — chưa làm)
- App-plane: trỏ `core-api` sang DB restore, verify boot + login + đọc portfolio, rồi failback.
- Fail giả lập backup (kill pg_dump giữa chừng) → xác nhận alert tới kênh.
- Lặp lại hàng tháng; ghi RTO/RPO mỗi kỳ vào `docs/evidence/audit-bl/BL-04/drill-YYYYMM.md`.
