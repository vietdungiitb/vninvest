#!/usr/bin/env bash
# BL-04: PostgreSQL automated backup — custom format + sha256 + TOC + off-site R2 + retention.
# Cron (prod host): 0 2 * * * root bash /opt/vninvest/infra/backup/pg-backup.sh >> /var/log/pg-backup.log 2>&1
# Env file (0600, chi tren VPS): infra/backup/backup.env gom BACKUP_DIR, DB_CONTAINER, PGDATABASE,
#   PGUSER, OFFSITE_ENABLED=1, RCLONE_REMOTE=vninvest-r2, RCLONE_BUCKET=vninvest-backups,
#   OFFSITE_KEEP_VERSIONS=1 (chi giu ban moi nhat tren R2 — goi free 10GB); ALERT_WEBHOOK tuy chon.
# Dump chay qua `docker exec` vao container DB (DB khong expose port ra host) — mau vnsaas
# scripts/backup-staging-postgres.sh. Goi qua `bash` de khong phu thuoc exec-bit khi deploy.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${ENV_FILE:-${SCRIPT_DIR}/backup.env}"
if [ -f "$ENV_FILE" ]; then set -a; . "$ENV_FILE"; set +a; fi

die() {
  echo "[FAIL] $*" >&2
  [ -n "${ALERT_WEBHOOK:-}" ] && curl -sf -X POST "$ALERT_WEBHOOK" -d "{\"text\":\"VNInvest PG backup FAILED: $*\"}" >/dev/null 2>&1 || true
  exit 1
}

DB_CONTAINER="${DB_CONTAINER:-vninvest-core-db}"
PGDATABASE="${PGDATABASE:-vninvest_core}"
PGUSER="${PGUSER:-vninvest}"
: "${BACKUP_DIR:?BACKUP_DIR must be set (backup.env)}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
OFFSITE_ENABLED="${OFFSITE_ENABLED:-1}"
RCLONE_REMOTE="${RCLONE_REMOTE:-vninvest-r2}"
RCLONE_BUCKET="${RCLONE_BUCKET:-vninvest-backups}"
OFFSITE_KEEP_VERSIONS="${OFFSITE_KEEP_VERSIONS:-1}"

TS="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP_DIR"
OUT="${BACKUP_DIR}/${PGDATABASE}_${TS}.dump"
START=$(date +%s)

docker ps --format '{{.Names}}' | grep -qx "$DB_CONTAINER" \
  || die "container '$DB_CONTAINER' khong chay"

if docker exec "$DB_CONTAINER" pg_dump -U "$PGUSER" -d "$PGDATABASE" -Fc --no-owner --no-privileges > "$OUT"; then
  [ -s "$OUT" ] || die "tep dump rong"
  sha256sum "$OUT" > "${OUT}.sha256"
  SIZE=$(du -h "$OUT" | cut -f1)
  DUR=$(( $(date +%s) - START ))
  echo "[OK] $OUT size=$SIZE duration=${DUR}s"
else
  die "pg_dump failed at $(date -u +%FT%TZ)"
fi

# Kiem tra toan ven: doc TOC tu chinh tep dump
TOC_FILE="${OUT}.toc.txt"
docker exec -i "$DB_CONTAINER" pg_restore -l < "$OUT" > "$TOC_FILE"
grep -q "TABLE DATA" "$TOC_FILE" || die "TOC khong co 'TABLE DATA' - tep dump hong?"
echo "[OK] TOC PASS ($(grep -c 'TABLE DATA' "$TOC_FILE" || true) bang co du lieu)"

# Off-site R2 — chi sau khi dump da qua kiem TOC. Retention chi vao prefix cha.
if [ "$OFFSITE_ENABLED" = "1" ]; then
  command -v rclone >/dev/null 2>&1 || die "OFFSITE_ENABLED=1 nhung khong tim thay lenh rclone"
  STAGE_DIR="$(mktemp -d)"
  trap "rm -rf '$STAGE_DIR'" EXIT
  cp "$OUT" "${OUT}.sha256" "$TOC_FILE" "$STAGE_DIR/"
  OFFSITE_DEST="${RCLONE_REMOTE}:${RCLONE_BUCKET}/${PGDATABASE}/${TS}/"
  OFFSITE_PARENT="${RCLONE_REMOTE}:${RCLONE_BUCKET}/${PGDATABASE}/"
  echo "[OK] Day off-site: $OFFSITE_DEST"
  rclone copy "$STAGE_DIR" "$OFFSITE_DEST" --retries 3 --retries-sleep 5s \
    || die "rclone copy off-site that bai"
  rclone check "$STAGE_DIR" "$OFFSITE_DEST" || die "rclone check off-site KHONG KHOP"
  echo "[OK] Off-site PASS (copy + check khop)"
  # Chi giu OFFSITE_KEEP_VERSIONS ban moi nhat tren R2 (mac dinh 1 — goi free 10GB,
  # dump ~1,1GB/ban; giu 30 ngay nhu truoc la ~33GB, vuot goi). Xoa chi sau khi ban moi da check khop.
  rclone lsf "$OFFSITE_PARENT" --dirs-only --max-depth 1 >/dev/null || die "khong liet ke duoc off-site de don dep"
  mapfile -t VERSIONS < <(rclone lsf "$OFFSITE_PARENT" --dirs-only --max-depth 1 | sort)
  echo "[OK] Off-site versions hien co: ${VERSIONS[*]:-(khong co)} — giu $OFFSITE_KEEP_VERSIONS ban moi nhat"
  if [ "${#VERSIONS[@]}" -gt "$OFFSITE_KEEP_VERSIONS" ]; then
    DELETE_COUNT=$(( ${#VERSIONS[@]} - OFFSITE_KEEP_VERSIONS ))
    for OLD_VERSION in "${VERSIONS[@]:0:$DELETE_COUNT}"; do
      echo "[OK] Xoa ban off-site cu: $OLD_VERSION"
      rclone purge "${OFFSITE_PARENT}${OLD_VERSION}" --retries 3 --retries-sleep 5s \
        || die "xoa ban off-site cu that bai: $OLD_VERSION"
    done
  fi
  echo "[OK] Off-site: da giu $OFFSITE_KEEP_VERSIONS ban moi nhat"
  rm -rf "$STAGE_DIR"
  trap - EXIT
else
  echo "[WARN] OFFSITE_ENABLED=0 — chi backup local"
fi

# Retention local: giu $RETENTION_DAYS ban moi nhat
ls -t "${BACKUP_DIR}/${PGDATABASE}_"*.dump 2>/dev/null | tail -n +$((RETENTION_DAYS + 1)) | xargs -r rm -f -- {}
ls -t "${BACKUP_DIR}/${PGDATABASE}_"*.dump.sha256 2>/dev/null | tail -n +$((RETENTION_DAYS + 1)) | xargs -r rm -f -- {} || true
ls -t "${BACKUP_DIR}/${PGDATABASE}_"*.dump.toc.txt 2>/dev/null | tail -n +$((RETENTION_DAYS + 1)) | xargs -r rm -f -- {} || true
echo "[OK] retention enforced (keep=$RETENTION_DAYS)"
echo "[OK] HOAN TAT $(date -u +%FT%TZ)"
