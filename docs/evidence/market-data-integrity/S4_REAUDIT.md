# RE-AUDIT ĐỘC LẬP — S4 / REQ-BE-M05 (2026-11-28)

- **Phạm vi:** backend slice S4 — management command `recover_whale_auction_canonical` + unit test; **code + unit-test only**, không staging write.
- **Ngày / baseline:** 2026-11-28 · worktree `m04-recovery-cmd` · branch `feat/m04-recovery-cmd` · base `origin/dev @ 7a227b810` · HEAD `727300b4d`.
- **Phương pháp:** read-only. Đối chiếu `docs/PLAN_MARKET_DATA_INTEGRITY_1127.md` §S4 (`:116-122`) + `CONSENSUS_1127.md` Q2 (`:6,29,42,80`) + `s4-gates.md`; đọc `git diff origin/dev...HEAD`, code, test, model, task chain; chạy gate tĩnh `check-multi-agent`. **Không** chạy pytest/docker/build/staging theo lệnh giao.

## Verdict

**AGREE (reservations)** — chấp nhận merge dưới dạng code+test, với 5 reservation bắt buộc (R1–R5) ghi rõ ở Findings/Kết luận. Predicate, safety và idempotency đúng; chain đúng ở mức dispatch; nhưng **O3 (xoá `IntradayTick` trước re-backfill) chưa được implement** → `--chain` có thể thành no-op, và evidence file chưa được commit.

## Kiểm chứng predicate & safety (file:line)

| Kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| `session_date < 2026-11-24` | Đúng, `__lt` (exclusive) | `recover_whale_auction_canonical.py:58` · `_CUTOFF` `:29` |
| `side in (buy, sell)` | Đúng | `:59` |
| `alert__source_ref__startswith='whale_tick:'` | Đúng | `:60` |
| Không dùng `session_phase`/`match_type` | Đúng (field không tồn tại — `models.py:76-95`) | `:11-14` |
| Khung ICT 14:30:01–14:59:59 | Đúng, inclusive cả 2 đầu; so sánh **wall-clock ICT** sau `astimezone(_VN)` | `:30-31,92-95` |
| Chuyển UTC | Đúng với cấu hình hiện tại: `USE_TZ=True` (`settings.py:356`), lưu UTC-aware, `_ict()` test tạo 14:45 ICT → 07:45 UTC (`:23-24`), read-back đổi lại ICT → test `bad` khớp | `settings.py:354,356` · test `:41` |
| Naive datetime | **Chưa phòng thủ**: `.astimezone()` trên datetime naive coi là giờ hệ thống (Docker thường UTC) → lệch 7h. Không phải bug hiện tại (USE_TZ=True) nhưng là rủi ro tiềm ẩn | `:94` (xem F-03) |
| Default dry-run | Đúng: `execute = execute and not dry_run`; không flag → nhánh dry-run, `return` trước mọi xoá | `:53,67-72` |
| Chỉ `--execute` xoá | Đúng; `--dry-run` thắng khi cả 2 truyền | `:53,75-79` |
| `--chain` chỉ dispatch khi execute **và** matched | Đúng; nằm sau `return` dry-run, điều kiện `options['chain'] and matched` | `:80-89` |
| Không ghi staging lúc import/test | Đúng: import-time chỉ định nghĩa hằng/class; test dùng `django.test.TestCase` → DB tạm; `apply_async` bị patch | test `:27-36,39,64` · command `:64-65` |
| Cascade / xoá alert cha | Đúng: `alert` là `OneToOneField(...primary_key=True)` chiều con→cha; xoá canonical **không** cascade lên alert ⇒ phải xoá显式; lọc `pk__in=alert_ids` + `source_ref__startswith` ⇒ không xoá alert ngoài predicate (PK là `id` auto của `UnifiedAlert`, `alert_id` ở canonical là FK tới nó) | `models.py:15,35,81-86` · command `:74-78` |
| Idempotent | Đúng: lần 2 không còn candidate → 0 | `:57-65,79` · test `:55-62` |

Chain RFC: `backfill_intraday_tick_system` tự dựng `celery_chain(detect_and_store_global_whale_alerts → materialize_session_facts → synthesize_intraday_bars_from_ticks)` (`data_ingest/tasks.py:2663-2672`) ⇒ dispatch 1 task đã thoả chain ở mức backfill. `backfill_session_facts_buckets` là management command riêng theo plan O10 (`:119`), **không** bắt buộc. Queue `enrichment_offhours` hợp lệ (`queue_policy.py:12,151-158`) nhưng ghi đè queue khai báo `manual_on_demand` của task (`tasks.py:2548`) — xem F-05.

## Chống xanh giả

- Fail-before: `CommandError: Unknown command`, 3 test error, `TEST_EXIT=1` (`s4-gates.md:19`) — yếu (chứng minh test đỏ khi thiếu command) nhưng hợp lệ theo yêu cầu.
- Pass-after: 4/4 OK theo evidence (`s4-gates.md:20`); **auditor không tự re-chạy** (bị cấm chạy pytest).
- 3 control âm tính đúng: `recent` (session_date ≥ cutoff, `:42`), `continuous` (10:30 ICT, `:43`), `other_source` (`tick_session:`, `:44-47`) — đều phải sống; test khẳng định count 4→3 (`:52,58`).
- Chain test sau fix `727300b4d` **assert đúng semantics**: dry-run+chain → `assert_not_called()` (`:66-67`); execute+chain → `call_count==1`, `symbol=='VIC'` (`:68-70`). Không còn nhầm "dry-run cũng dispatch".
- Điểm yếu còn lại: test không phủ boundary 14:30:01 / 14:59:59, không phủ datetime naive, không phủ trường hợp tick còn tồn tại (O3).

## Findings (ID | mức | file:line | thực tế | tác động | đề xuất)

| ID | Mức | file:line | Thực tế | Tác động | Đề xuất |
|---|---|---|---|---|---|
| F-01 / R1 | **HIGH** | command `:80-89` · `tasks.py:2604-2615` · plan `:120,144` | `--chain` dispatch backfill nhưng **không xoá `IntradayTick`** theo `(symbol,date)`; presence-check của backfill trả `skipped` khi tick còn tồn tại → không chạy chain detect→materialize→synthesize | Recovery vô hiệu trên canary còn tick; probe `0% I-1` / skew `<85%` không đạt dù command báo "da dispatch" | Trước khi dùng `--chain` trên staging: thêm bước purge tick do Owner duyệt (hoặc flag `--purge-ticks` chỉ khi `--execute`) + test chứng minh backfill chạy khi tick đã sạch; nếu không sửa code, ghi **điều kiện tiên quyết bắt buộc** vào `s4-gates.md` |
| F-02 / R2 | MED | command `:34-35,55,92-95` | `_ict_to_utc` không bao giờ được gọi; `day_start` truyền vào `_atc_window` dưới tên `_unused` và bị bỏ qua | Code chết, tạo cảm giác sai về chuyển UTC; dễ gây nhầm khi review | Xoá `_ict_to_utc`, `day_start`, tham số `_unused`; giữ nguyên logic `astimezone(_VN)` đã đúng |
| F-03 / R3 | MED (latent) | command `:94` · `settings.py:354,356` | `.astimezone()` xử lý datetime naive theo giờ hệ thống; đúng hôm nay vì `USE_TZ=True` + dữ liệu UTC-aware (test `:23-24`) | Nếu đổi `USE_TZ` hoặc có row legacy naive → lệch 7h, xoá nhầm/sót row | `if not timezone.is_aware(executed_at): executed_at = timezone.make_aware(executed_at, dt_timezone.utc)` trước khi đổi TZ |
| F-04 / R4 | LOW | command `:83-84` | Mỗi symbol chỉ dispatch **1 date** (row đầu tiên) dù có thể có nhiều ngày bad | Symbol có bad row nhiều ngày chỉ re-backfill 1 ngày | Lặp `sorted({(row.symbol, row.session_date)})`, hoặc ghi rõ giới hạn "canary 1 ngày" trong help/gates |
| F-05 / R5 | LOW | command `:87` · `tasks.py:2548` · `queue_policy.py:151-158` | Ghi đè queue `manual_on_demand` của task thành `enrichment_offhours` | Lệch routing policy; nếu worker offhours không consume task này thì job treo | Xác nhận coordinator; nếu không bắt buộc, bỏ `queue=` để dùng default |
| F-06 | MED (protocol) | `git status`: `?? docs/evidence/market-data-integrity/s4-gates.md` | Evidence file **chưa được commit**, nằm ngoài `git diff origin/dev...HEAD` | PR thiếu bằng chứng fail-before/pass-after | `git add` trước merge (áp dụng cả file RE-AUDIT này) |
| F-07 | LOW (protocol) | `CLAIMS.md` row S4 · ledger head `Entry 696` | Chưa có Entry ledger; claim ghi "Entry cap nhat sau rebase" | Ledger drift | Lúc merge đọc lại head và append Entry kế tiếp (dự kiến 697, **phải re-check sau rebase**) |
| F-08 | LOW | command `:31,94` | `wall <= time(14,59,59)` loại tick `14:59:59.x` (microgiây) | Sót vài row ATC giây cuối | Nếu ý định cả giây: `wall < time(15,0,0)` |

Không có finding nào về: sai chiều cascade, xoá nhầm alert (F-01 loại trừ), ghi staging lúc import/test, migration, deny-list, hay sai số migration.

## Cổng đã chạy / CHƯA CHẠY

**Đã chạy (auditor, read-only):**
- `git status --short`, `git log --oneline -8`, `git merge-base origin/dev HEAD` = `7a227b810`; changed files = 3 (CLAIMS + command + test), **không migration, không deny-list**.
- `node packages/web/scripts/check-multi-agent.mjs` → **PASS** (`0 lỗi, 0 trùng số migration`); các dòng `! ... không tồn tại` là cảnh báo stale path từ claim cũ, không phải lỗi của slice này.
- Đọc/đối chiếu plan §S4, consensus Q2, model, task chain, settings; `grep enrichment_offhours` xác nhận queue hợp lệ.

**CHƯA CHẠY / bị khóa:**
- BE pytest 4/4 và `py_compile` — **chỉ theo evidence** (`s4-gates.md:20,28`), auditor không tự re-chạy theo lệnh; không suy diễn "chắc xanh".
- `--dry-run` staging thật, `--execute`, `--chain` — **CẤM** theo Q2 (`CONSENSUS_1127.md:80`) cho tới Owner duyệt snapshot 4 bảng + canary VIC/FPT/VNM.
- Probe I-1/I-4, S6 reconciliation — chờ deploy/chạy thật.
- `pre-push-gate.mjs`, PR, `agent-sync`, append Entry ledger — trước merge; Entry phải đọc lại head lúc đó.

## Kết luận (B9 readiness + Entry)

- **B9 (merge/re-audit) readiness: CÓ ĐIỀU KIỆN.** Code+test có thể vào PR vì nằm đúng scope "không ghi staging"; merge chờ (a) commit evidence + file này, (b) xử lý/ghi rõ R1, (c) append Entry ledger sau rebase. Không có blocker bắt buộc sửa lại predicate hay cascade.
- **Thi hành staging: CHƯA SẴN SÀNG.** R1 phải đóng trước bất kỳ `--execute --chain` thật; mọi bước staging vẫn thuộc Owner (Q2=KHÔNG ghi).
- **Entry:** dự kiến `Entry 697` (head hiện tại `696`) — **re-check tại merge**, không tự đặt số cứng. Sau khi merge: cập nhật claim `done/released`, append Entry, và ghi rõ R1–R5 là reservation còn sống cho lần thi hành staging.
