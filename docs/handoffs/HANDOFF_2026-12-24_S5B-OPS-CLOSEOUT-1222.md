# HANDOFF — S5B-OPS-CLOSEOUT-1222 (Slice 5 closeout)

**Ngày:** 2026-12-24 · **Branch:** `feat/s5b-ops-closeout-1222` · **Claim:** `S5B-OPS-CLOSEOUT-1222` agent `s5b-ops-closeout-1222`.

- **(a) Trạng thái đạt được:** Entry 788 đã cấp; ledger vùng `Entry >= 766` đã khử trùng (`776/780/782` gộp, `live-fix-2 → 787`, `766` chuyển chỗ), head 23 entry giảm dần duy nhất, max 788. Runbook pepper cập nhật DEC-03 (staging 5 / prod 20) + AC4 snippet + mốc rotation `2026-12-24T16:20:39+07:00` + dormant baseline 5. `gates.md` telemetry 20–24/12 (ws ticket 0/0/39/69/4, sse/token 0 hết), DEC-02 **CHƯA ĐẠT** (0 ngày hợp lệ), pepper **ĐÃ BẮT ĐẦU** chờ soak, 7 điều kiện (1–5 PASS, 6 CHƯA ĐỦ, 7 PR này), Master Plan **CHƯA `CLOSED`**. FINAL_REPORT cập nhật PR #746/#755, range `#735…#755`, SSOT 14–18/12, DEC-05 NO-GO, 7 điều kiện, link audit. Commit sha cuối của branch sẽ do coordinator merge; Entry 788 ghi slice này. Cái CHƯA xong: AC4 rolling 7 ngày, gỡ PREVIOUS, flip compat, revoke dormant, S10 NO-GO giữ nguyên.

- **(b) Việc dang dở + lệnh tái hiện (copy-paste được):**
  - Kiểm telemetry hằng ngày (chỉ đọc, `TZ=Asia/Ho_Chi_Minh`, key thật, không in secret):
    ```bash
    export TZ=Asia/Ho_Chi_Minh
    for d in $(seq 0 6); do
      DAY=$(date -d "-$d day" +%Y%m%d)
      WT=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:ws:method:ticket:$DAY" || true)
      WK=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:ws:method:token:$DAY" || true)
      ST=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:sse:method:ticket:$DAY" || true)
      SK=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:sse:method:token:$DAY" || true)
      echo "$DAY ws(ticket=${WT:-0},token=${WK:-0}) sse(ticket=${ST:-0},token=${SK:-0})"
    done
    ```
    Công thức ngày hợp lệ (staging DEC-03): `ws_token==0 ∧ sse_token==0 ∧ ws_ticket>=3 ∧ sse_ticket>=2` (prod `ws>=10 ∧ sse>=10`, tổng `>=20`).
  - Mốc ≥2026-12-31: sau soak ≥7 ngày (hoặc dormant==0), chạy lại dormant query trong runbook bước 7; nếu còn PAT dormant nội bộ → revoke tường minh từng cái + ghi evidence; chỉ sau đó gỡ `CORE_PAT_PEPPER_PREVIOUS`, recreate, verify `len(_pat_peppers())==1` (không in giá trị pepper).
  - Điều kiện đặt `WS_ALLOW_QUERY_TOKEN_COMPAT=false`: đủ 3 cổng AND DEC-02 (cả 2 slice FE/Mobile ship + 7 ngày liên tiếp `token==0` trên cả `ws` và `sse` bằng key thật + mỗi ngày đạt ngưỡng DEC-03); sau đó set false trong `/opt/vninvest/compose.staging.env`, recreate `core-api`, verify `?token=` bị từ chối (`401`/`403`) còn `?ticket=` thông (`200`/`101`).

- **(c) Blocker cần Owner:** điều kiện 6 chưa đủ (PREVIOUS còn, compat còn true); xác nhận ship Slice 4B widget (repo widget) và revoke 5 dormant PAT nội bộ; KBS chặn IP VPS `14.225.255.47` (DEC-09, không làm proxy).

- **(d) Bài học / lesson:** mọi env mới phải có compose passthrough + verify bằng phép đếm SET/len không lộ secret; tên key telemetry trong handoff cũ sai → phải đọc `ws_auth_metrics.py` key thật; `source='dnse_ws'` không được tin khi chưa trace call-path; ledger đánh số theo max thực tế (`785`) chứ không theo proposal cũ; không tuyên bố CLOSED khi AC/CONTRA còn treo.

- **(e) Danh sách file/branch/worktree còn lại + trạng thái claim:** 6 file doc chạm (`docs/CODE_CHANGE_AUDIT_LEDGER.md`, `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md`, `docs/evidence/s5b-ops-closeout-1222/gates.md`, `docs/handoffs/MASTER_PLAN_FINAL_REPORT_2026-12-22.md`, `docs/handoffs/HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md`, `docs/handoffs/HANDOFF_2026-12-24_S5B-OPS-CLOSEOUT-1222.md`); branch `feat/s5b-ops-closeout-1222`; worktree `D:\Mujoco Projects\wt\vninvest-s5b-closeout-1222`; claim `S5B-OPS-CLOSEOUT-1222` (đóng sau merge bởi coordinator); 2 file untracked gốc (audit + FINAL_REPORT) đã được xử lý trong PR này.

- **(f) Cổng đã chạy với exit code:** B3 2 auditor `deepseek#max` (AGREE) + `mimo` (PASS) trên plan v2 commit `3bba48b0c`; B8: iceman AGREE (blocker va chạm đóng tại confirm trên 3d9f0f4f1) + hy4 AGREE/PASS confirm (ngoại lệ planner=auditor2 do Owner chỉ định, đã khai báo xung đột). Verify ledger: head=23 unique=23 descending=True max=788; sentinels 782 (plan 1, pr 1), 776 (plan 1, pr 1). Runbook: old_threshold=0, single_source=1, dec03=5, ac4_keys=1, tz=2, rotation_ts=2, prepop=1. Gates: telemetry_days=5, conditions=7, dec02=1, rotation=1, not_closed=1, prepop=1, scope_note=1. FINAL_REPORT: PR746=1, PR755=1, pr_range_new=1, stale_pr_range=0, DEC05=2, audit_link=1, ssot_14_18=7, stale_2585=0, stale_49=0, stale_ac2_ac12=0, stale_threshold=0. Handoff: sections=6, repro_cmds>=3, secret_like=0. **CHƯA CHẠY:** VPS telemetry/rotation/PAT revoke (ngoài scope, theo lịch). GBrain writeback: none (không có durable fact mới ngoài evidence đã ghi).