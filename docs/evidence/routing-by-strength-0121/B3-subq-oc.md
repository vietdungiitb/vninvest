# B3 verdict — ROUTING-BY-STRENGTH-0121 (ghế 2)

> Ngày: 2026-12-18 · Worktree: `D:\Mujoco Projects\wt\routing-by-strength-0121` · Branch `feat/routing-by-strength-0121`
> Đối tượng: `docs/PLAN_ROUTING_BY_STRENGTH_0121.md` @ `42587e77a` (HEAD khi audit)
> Phạm vi: chỉ đọc code + viết verdict. KHÔNG chạy test mới, KHÔNG sửa source. Heartbeat claim `ROUTING-BY-STRENGTH-0121` đã chạy đầu phiên (`npm run claim:heartbeat`).
> Không đọc verdict ghế còn lại trước khi chốt: thư mục evidence có `B3-iceman-go.md` nhưng tôi không mở.

**Identity (theo brief):**
- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder dự kiến: `opencode-go/subq-savant-1.4-free#max`
- auditor ghế 2 (tôi): `opencode/subq-savant-1.4-free#max`
- auditor còn lại: `opencode-go/iceman-contributor-free` (highest-variant: none-available)

## 1. Verdict

**NEED_REVISION** — 0 blocker · 6 major · 7 minor.

Hướng plan đúng (SSOT bảng hằng số, fail-closed, giữ `preferred_provider` advisory, DNSE cấm domain nhạy cảm, corporate actions VCI-only). Nhưng 6 điểm major dưới đây phải đóng trước khi code: ngữ nghĩa config chưa xác định; regression matrix false-green và thiếu test ghim thứ tự; listing DNSE thiếu credential; KBS-first company/financials chưa được phân tích dưới IP-block đã biết; AC8 không đo được; kill-switch rollback không có test.

## 2. Bảng đối chiếu (plan nói ↔ code thật)

| # | Plan | Code thật @ 42587e77a | Kết quả |
|---|---|---|---|
| 1 | §0#1 `_build_intraday_source_candidates` 199-210 `[preferred]+VCI/KBS/DNSE/SSI` | `vnbroker_adapter.py:199-210`, `_INTRADAY_FALLBACK_SOURCES` :153 | KHỚP |
| 2 | §0#3 realtime price 712-772 | `vnbroker_adapter.py:712-772` | KHỚP |
| 3 | §0#4 price board 796-942 | `vnbroker_adapter.py:796-942` | KHỚP |
| 4 | §0#5 daily history 975-1116 | `vnbroker_adapter.py:975-1116` | KHỚP |
| 5 | §0#6 listing 1118-1161 | `vnbroker_adapter.py:1118-1161` | KHỚP |
| 6 | §0#7/8 company 1637-1759 / financials 1760-1864 | `vnbroker_adapter.py:1637-1759,1760-1864` | KHỚP |
| 7 | §0#9 corporate actions ingest 152-225 | `market_data/corporate_actions/ingest.py:152-225` | KHỚP |
| 8 | §0#10-13 budget/circuit | `provider_budget.py:37-53,338-401`; `vnbroker_provider_health.py:194-195,1068-1179` | KHỚP |
| 9 | §0#14 SOC config 158-275 | `service_ops/domain_configs/vnbroker.py:158-275` | KHỚP |
| 10 | §0#15 provider catalog `vci,kbs,dnse,ssi` | `service_ops/provider_catalog.py:8-36` chỉ có vci,kbs,dnse | **SAI** |
| 11 | §3.1:152 `is_circuit_open(source, domain='realtime')` | `vnbroker_adapter.py:329` `_circuit_open_provider(symbol_upper, source)` + `:332` `acquire_probe(..., domain='realtime')` | **SAI** |
| 12 | §3.5:180 thêm circuit check "nếu chưa có" | đã có `acquire_probe(source, domain='company')` `:1645`; `'financials'` `:1769` | **SAI** |
| 13 | AC6:59 budget key `budget:{provider}:{domain}` | thật: `{prefix}:budget:{bucket}`, bucket = provider (non-DNSE) hoặc `dnse:{sub}` (`provider_budget.py:231-241,301-307`) | **SAI** |
| 14 | §4.3 metrics key `core:1:metrics:provider:{provider}:{domain}:{outcome}:1h` | `provider_metrics.py:44-45` + cache KEY_PREFIX/VERSION | KHỚP format |
| 15 | §2.2:113 metrics domain `corporate_actions`, `listing` | `provider_metrics.py:21-22` chưa có; corporate ingest không gọi `record_provider_call` | **CHƯA CÓ** |
| 16 | §2.5:145 listing VCI/KBS→DNSE | `vnbroker_adapter.py:1128-1130` không truyền credential; `DNSEListing` cần key (`vnbroker` 3.11.0 `explorer/dnse/listing.py:60-64`); resolver chỉ nhận realtime/backfill (`identity_access/broker_credentials.py:12,32-35`) | **THIẾU** |
| 17 | §2.4:138-140 KBS circuit "sẽ mở sau failure" | timeout 30s × retry 3 (`vnbroker` 3.11.0 `config.py:12-20`), không có latency AC | **CHƯA ĐỦ** |
| 18 | AC7:60 baseline `5b10f733d` | là commit cha của plan `42587e77a`; origin/dev = `fa5876219` | KHỚP (baseline nhánh claim, không phải dev) |
| 19 | §8 lessons | L-002 `multi-agent.md:19`; L-M02 `:94`; L-005 `:55`; L-B01 `backend.md:6`; L-B02 `:20`; L-V01 `verification.md:10`; L-V04 `:73`; L-G02 `build-gates.md:19`; L-M08 `multi-agent-2.md:48` | KHỚP toàn bộ |
| 20 | §5:246 runbook VPS §12 | `docs/STAGING_VPS_RUNBOOK.md:421` §12; BE + teardown §12.3 `:442-475` | KHỚP |

## 3. Findings
### Major

**O1 [MAJOR] Ngữ nghĩa `preferred_provider` chưa xác định; blast radius chưa liệt kê.**
- Plan: `§2.1:74` "SOC ... chỉ có thể thu hẹp chain ... không thể đổi thứ tự bất biến"; `§2.3:120` "bảng thắng, config chỉ advisory"; `§2.3:129` "preferred ... chỉ có thể giữ provider đó nếu nó đã nằm trong chain".
- Vấn đề: nếu preferred hợp lệ nhưng đứng thứ 2 (vd KBS trong daily `[VCI,KBS]`) thì (a) bỏ qua preferred → VCI chạy trước, hay (b) đưa preferred lên đầu? Hai cách cho hành vi khác nhau hoàn toàn; plan không nói.
- Call sites thật của `_normalize_supported_source`/`_resolve_realtime_source`: `vnbroker_adapter.py:201,489,496,506,721,832,951,1124,1170,2150`. §2.2 chỉ map entrypoint; `sync_cached_symbol_groups` (`:2108-2150`) và console preview không được map.
- Test đang ghim hành vi preferred-first: `service_ops/tests/test_vnbroker_console.py:80-82`; `service_ops/tests/test_soc_tasks.py:1144-1158,1181-1200,1203-1213,1215-1230`.
- Claim JSON hiện không phủ `service_ops/**` → nếu các test này đỏ, coder không được phép sửa chúng trong claim này.
- Cần đóng: chốt một quy tắc duy nhất (đề xuất: thứ tự bảng bất biến, preferred chỉ là filter + log), định nghĩa domain cho caller không có domain (hoặc giữ legacy default), liệt kê từng call site + hành vi kỳ vọng, và cập nhật/khai báo rõ các test bị đổi (claim amend nếu cần).

**O2 [MAJOR] Regression matrix chạy ở chế độ legacy (false green) và thiếu file test ghim thứ tự provider.**
- Plan: `§2.3:131-134` kill-switch `PROVIDER_ROUTING_V2_ENABLED` TESTING default false; `§4.2:214-227` danh sách matrix; `AC7:60` "không đỏ mới".
- Hệ quả: matrix chạy dưới TESTING → flag false → toàn bộ là code legacy → không kiểm tra đường mới (vi phạm tinh thần L-V01: phép đo phải có đối chứng). Khi chạy với `PROVIDER_ROUTING_V2_ENABLED=true`, các test ghim thứ tự cũ đỏ mà plan không liệt kê:
  - `service_ops/tests/test_soc_tasks.py:1144,1181,1203,1215` (requested source = KBS)
  - `service_ops/tests/test_vnbroker_console.py:82`
  - `market_data/tests/test_vnbroker_batch_symbol_filter.py:25` (patch `_resolve_realtime_source`)
  - `market_data/tests/test_vnbroker_adapter_circuit_fallback.py:41,53,69,77,95` (đã có trong matrix nhưng patch `_resolve_realtime_source`; nếu hàm bị bỏ → cả file lỗi)
- Cần đóng: chạy matrix HAI chế độ (legacy + env true), liệt kê từng test kỳ vọng đổi màu kèm owner; thêm 3 file thiếu vào matrix; chốt `_resolve_realtime_source`/`_build_intraday_source_candidates` có được giữ làm shim tương thích hay không (nhiều test patch trực tiếp chúng).

**O3 [MAJOR] Nhánh DNSE của listing không chạy được: thiếu credential, resolver không nhận purpose listing; plan không đề cập.**
- Plan: `§2.5:145`, `§3.8:195-199`, `AC5:58`.
- Code: `fetch_listing_symbols` tạo `listing_class(source=normalized_source)` không truyền api_key/secret (`vnbroker_adapter.py:1128-1130`); `fetch_symbol_group_members` y hệt (`:1200-1211`). `DNSEListing.__init__` bắt buộc key/secret hoặc env `DNSE_API_KEY/SECRET`, thiếu thì `ValueError` (`vnbroker` 3.11.0 `explorer/dnse/listing.py:60-64`). Resolver SSOT chỉ chấp nhận purpose `realtime`/`backfill` (`identity_access/broker_credentials.py:12,32-35`). Staging không có DNSE env (`docs/AUDIT_DNSE_COMPANY_EVENTS_20261121.md:12`).
- Hiện tại nếu source resolve ra DNSE, lỗi credential bị catch rồi trả seed rows gắn nhãn `source='DNSE'` (`vnbroker_adapter.py:1157-1160`) — nhãn sai nguồn dữ liệu; plan phải tránh lặp lại.
- Ghi nhận thêm: endpoint DNSE listing là instruments API thật (`get_instruments`, dnse listing.py:94), KHÔNG phải security_definition.
- KBS listing cũng bị IP-block từ VPS (`docs/CODE_CHANGE_AUDIT_LEDGER.md:69`) → trên staging chain thực tế chỉ VCI chạy; DNSE leg sẽ ném ValueError hoặc phải có env.
- Cần đóng: chỉ định cách cấp credential cho listing (thêm purpose `listing` vào resolver + truyền key, hoặc tái dùng `realtime`), hoặc tuyên bố rõ DNSE leg chỉ best-effort khi có env; thêm test âm/dương cho nhánh này và ghi hành vi khi KBS bị block vào AC5.

**O4 [MAJOR] KBS-first cho company/financials dưới IP-block đã biết: chưa có phân tích timeout/latency hay AC.**
- Plan: `§2.4:136-140` chỉ 2 dòng, trong đó câu "rơi về DNSE (listing) hoặc empty (company/financials nếu KBS primary fail và VCI fallback)" tự mâu thuẫn (đã có VCI fallback thì không phải empty).
- Bằng chứng: KBS DROP IP từ VPS (`docs/CODE_CHANGE_AUDIT_LEDGER.md:69`, `:4`); timeout HTTP mặc định 30s, retry 3, backoff 2→10s (`vnbroker` 3.11.0 `config.py:12-20`); company facade retry từng method (`vnbroker` `api/company.py:73-121`); adapter KHÔNG truyền timeout/max_retries từ SOC (không có tham chiếu trong `vnbroker_adapter.py`); chính comment S2 đã mô hình hoá worst case 166s cho 1 method (`vnbroker_provider_health.py:55`).
- `fetch_company_info` chạy đồng bộ trong API view (`market_data/stock_mgmt_native_views.py:1918`), financials cũng trong view (`:3659`).
- Circuit mở sau 5 failure liên tiếp (mặc định `vnbroker_provider_health.py:47`; Lua `:560-562`) → với mỗi aggregate mất hàng phút, `KBS:company/financials` có thể đóng circuit rất lâu trong khi request nào cũng chờ KBS trước.
- Cần đóng: thêm AC latency (vd ≤ N giây khi KBS unreachable), verify KBS reachability từ VPS trước deploy (curl timeout), và chọn một biện pháp: VCI-first cho company/financials tới khi KBS mở chặn; fail-fast cho connect-timeout (mở circuit sau 1-2 attempt); hoặc truyền connect timeout ngắn từ SOC vào vnbroker. Đồng thời định nghĩa fallback khi KBS trả partial/empty.

**O5 [MAJOR] AC8 post-deploy không đo được (thiếu giá trị kỳ vọng, thiếu budget key, thiếu domain thật).**
- Plan `§4.3:229-242`, `AC8:61`.
- Thiếu: expected value/threshold cho từng metric; budget key (`{prefix}:budget:dnse:trades`, `...:dnse:meta`, `...:vci`; `provider_budget.py:301-307`); domain set bỏ sót `intraday_tape_history` và `realtime_price` (có thật: `provider_metrics.py:21-22`; `vnbroker_adapter.py:1591,741`); domain `corporate_actions`/`listing` chưa tồn tại trong metrics (`provider_metrics.py:21-22`; ingest corporate không gọi `record_provider_call`); không kiểm credential DNSE realtime có thật (`resolve_dnse_credentials('realtime')`); không ghi trạng thái trước deploy (`VnbrokerRuntimeConfig.data_source=VCI` theo ledger `:8`) và delta hành vi kỳ vọng (intraday DNSE-first).
- Cần đóng: AC8 dạng bảng key → kỳ vọng (vd `DNSE:intraday:success ≥ 1`; `DNSE:company:* == 0/absent`; nếu KBS blocked thì `KBS:company:error` và `circuit:kbs:company=open`, `VCI:company:success` chứng minh fallback), kèm budget keys, cả `realtime_price` + tape history, precheck credential và giá trị hiệu lực của flag.

**O6 [MAJOR] Kill-switch rollback không có test/AC.**
- Plan `§2.3:131-134` + `§6:269-271` dựa vào `PROVIDER_ROUTING_V2_ENABLED=false`; `§4.1:203-212` không có test nào cho flag này.
- Production default true nghĩa là deploy đổi hành vi ngay; rollback là van an toàn duy nhất nhưng chưa được chứng minh. S1/S2 đều có parity test cho kill-switch của chúng.
- Cần đóng: test `env=false` → candidate order/hành vi legacy y như baseline (cùng assert với test cũ), và một AC verify/rollback trên staging.
### Minor

**O7 [MINOR] Sub-bucket `dnse:trades` chia sẻ giữa intraday realtime và backfill; plan không nói fall-through khi budget từ chối.**
- `_DNSE_SUB_BUCKET` map intraday/intraday_tape/intraday_tape_history/realtime_price → `trades` (`provider_budget.py:37-53`); seed trades 120 rpm / burst 20 (`management/commands/seed_provider_budget.py:27-31`); `_fetch_intraday_frame` khi DNSE budget bị từ chối thì `continue` sang VCI (`vnbroker_adapter.py:347-349`); tape history cũng tiêu bucket trades (`:1486`).
- Plan `§3.1:153` chỉ "giữ nguyên budget". AC2 chỉ có fail/circuit-open, không có budget-denied.
- Cần: ghi rõ hành vi khi budget từ chối (rơi VCI + log + metric), thêm case budget-denied vào AC2, ghi nhận việc dùng chung bucket với backfill.

**O8 [MINOR] Citation sai thực tế trong plan.**
- `§0#15` nói provider catalog có `ssi`; thực tế chỉ vci/kbs/dnse (`provider_catalog.py:8-36`).
- `§3.1:152` nói `is_circuit_open(source, domain='realtime')`; thực tế `_circuit_open_provider(symbol, source)` (`vnbroker_adapter.py:329`) + `acquire_probe(..., domain='realtime')` (`:332`).
- `§3.5:180` nói thêm circuit check "nếu chưa có"; đã có `acquire_probe(source, domain='company')` (`:1645`) và `'financials'` (`:1769`).
- Cần: sửa citation; mô tả đúng phần còn thiếu (vòng chain + release probe giữa provider) để tránh coder thêm logic circuit trùng.

**O9 [MINOR] Quyết định thiết kế đẩy cho auditor; đếm entrypoint không nhất quán.**
- `§3.7:192` "nếu không wire circuit ... ghi CHUA WIRE ... tuỳ auditor"; `§10:302-303` "có thể map sang company nếu auditor yêu cầu", "S4 có thể wire hoặc để default tuỳ auditor".
- `§2.2:103-114` có 10 dòng entrypoint; `§4.1:209` test "cho 6 entrypoint"; `SCOPE:35` "wire chain vào 6 entrypoint". Không rõ 6 là entrypoint nào.
- Cần: chốt ngay trong plan (wire hay không + lý do) và liệt kê đúng danh sách entrypoint.

**O10 [MINOR] Semantics chain cho `fetch_intraday_tape_history` và `fetch_realtime_price` chưa định nghĩa.**
- Tape history là DNSE-only (`vnbroker_adapter.py:1433-1476`; circuit `intraday_history` `:1471`; budget `intraday_tape_history` `:1486`) nhưng `§2.2:106` map routing domain `intraday` (DNSE,VCI,KBS). Khi DNSE budget/circuit từ chối: hiện trả `[]` (`:1670-1673`) hoặc raise (`:1487-1490`); plan chỉ nói "DNSE primary, fail-closed nếu thiếu cred".
- `fetch_realtime_price` chỉ resolve một source và gọi một lần (`:721-771`); `§3.4:171-175` nói dùng chain nhưng không nói có vòng fallback hay không, provider thứ hai có budget/circuit không.
- Cần: định nghĩa per-entrypoint: dùng cả chain (loop) hay chỉ phần tử đầu; empty/fail/denied xử lý thế nào.

**O11 [MINOR] `corporate_actions` không có consumer thật của bảng.**
- `corporate_actions/ingest.py:152-164` import trực tiếp `VCICompany`, không có tham số provider, không gọi `get_provider_chain`; `§3.7:189-193` chỉ thêm guard cho param giả định và circuit tuỳ chọn.
- Nếu bảng là SSOT thì entry này hoặc phải wire qua bảng, hoặc ghi rõ là declarative-only. Metric `corporate_actions` cũng cần thêm `record_provider_call` mới có.

**O12 [MINOR] Chọn 7 domain từ bảng 12 domain của strategy mà không ghi lý do loại.**
- `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md:162-175` có thêm depth/foreign/index/news. Plan `§1:46-53` chỉ 7 domain, không nói 5 domain kia ngoài scope S4 hay không có entrypoint.

**O13 [MINOR] Runbook tham chiếu đúng nhưng thiếu lệnh cụ thể.**
- `docs/STAGING_VPS_RUNBOOK.md` §12 tồn tại (`:421`), §12.3 có quy trình container một lần + DB tạm + teardown bước 4 (`:442-475`).
- Plan `§5:246` chỉ nói "Đọc runbook VPS §12" và đưa lệnh chung; không copy lệnh one-shot/teardown. Cần trích đúng sub-step 12.3.0–12.3.4 (hoặc paste lệnh) để B6/B7 không tự diễn giải.

## 4. Trả lời 7 trọng tâm (tóm tắt)

| # | Trọng tâm | Kết luận |
|---|---|---|
| 1 | KBS IP-block | O4 major: plan chưa xử lý timeout/latency; circuit có thể không mở kịp; cần AC + biện pháp fail-fast. |
| 2 | DNSE sub-bucket | O7: bucket `dnse:trades` dùng chung realtime + backfill; budget từ chối → rơi VCI (code có, plan không nói). |
| 3 | Listing DNSE | O3 major: endpoint thật `get_instruments`, nhưng thiếu credential; resolver không nhận purpose listing. |
| 4 | Config precedence | O1 + O6: ngữ nghĩa preferred chưa chốt; staging `data_source=VCI` sẽ đổi intraday sang DNSE-first ngay khi deploy; AC8 không đo, rollback không test. |
| 5 | Test matrix legacy | O2 major: matrix chạy legacy (false green); thiếu `service_ops/tests/test_soc_tasks.py`, `test_vnbroker_console.py`, `test_vnbroker_batch_symbol_filter.py`; baseline `5b10f733d` hợp lệ (parent của plan, không nằm trên origin/dev). |
| 6 | AC8 verify | O5 major: metrics key đúng format; thiếu budget key, thiếu domain `realtime_price`/`intraday_tape_history`, thiếu giá trị kỳ vọng; nhãn `CHUA CHAY` dùng đúng L-G02. |
| 7 | Lessons + runbook | Lessons: tất cả ID/file dẫn trong §8 tồn tại đúng (multi-agent.md:19,94; backend.md:6,20; verification.md:10,73; build-gates.md:19; multi-agent-2.md:48). Runbook §12 đúng; thiếu lệnh cụ thể (O13). |

## 5. Lessons áp dụng trong audit này
- L-V01: mọi kết luận có đối chứng dương (ví dụ test ghim thứ tự tồn tại thật, không suy diễn).
- L-V04: ghi cả test khẳng định provider hợp lệ chạy và test DNSE không chạy khi cần.
- L-G02: ghi `CHUA CHAY` cho test/deploy tôi không chạy thay vì suy diễn PASS.
- L-B02: test của slice nằm ở cả `market_data/tests` và `data_ingest/tests`/`service_ops/tests`.
- L-M08: dọn container/worktree/DB tạm sau test VPS.

## 6. CHUA CHAY
- Test suite: `CHUA CHAY` — B3 chỉ đọc plan/code, chưa có code mới; tôi không chạy test.
- Deploy/staging verify: `CHUA CHAY` — thuộc B7.
- Đo latency KBS thật từ VPS: `CHUA CHAY` — cần deploy/probe; đề xuất lệnh `curl -sS -m 35 -o /dev/null -w '%{time_total}' <KBS URL>` từ container staging (không chạy ở đây).

## 7. Kết luận
NEED_REVISION. Đóng O1–O6 (hoặc waiver có điều kiện của Owner/coordinator ghi rõ ai đóng ở stage nào) trước khi vào B6. Các minor O7–O13 có thể đóng ở B6/B8 nếu được ghi rõ trong plan/consensus.