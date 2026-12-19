# B3 verdict vòng 2 — ROUTING-BY-STRENGTH-0121 (ghế 2)

> Ngày: 2026-12-18 · Worktree: `D:\Mujoco Projects\wt\routing-by-strength-0121` · Branch `feat/routing-by-strength-0121`
> Đối tượng: `docs/PLAN_ROUTING_BY_STRENGTH_0121.md` @ `1fc42cad5` (revision B3 vòng 1)
> Đã đọc: verdict r1 của tôi `B3-subq-oc.md` (ae2906f9e) + slot kia `B3-iceman-go.md` (6156335d5). KHÔNG đọc verdict r2 slot kia trước khi chốt.
> Phạm vi: chỉ đọc code/plan + viết verdict. KHÔNG chạy test mới, KHÔNG sửa source. Heartbeat claim `ROUTING-BY-STRENGTH-0121` đã chạy đầu phiên.

**Identity (theo brief):**
- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder dự kiến: `opencode-go/subq-savant-1.4-free#max`
- auditor ghế 2 (tôi): `opencode/subq-savant-1.4-free#max`
- auditor còn lại: `opencode-go/iceman-contributor-free` (highest-variant: none-available)

## 1. Verdict r2

**NEED_REVISION** — 0 blocker · 2 major còn sót · 16 minor.

Revision đóng được phần lớn r1: preferred chốt FILTER, danh sách call site + claim 11 file (có service_ops/identity_access), tách `intraday_tape_history`, ma trận fallthrough, AC10 kill-switch, matrix bổ sung 3 file, DNSE listing có purpose/AC. Hai major còn sót:
- **O1r**: chưa gán `domain` cho từng call site resolve/normalize ⇒ contract `get_provider_chain(domain, ...)` chưa code được không đoán.
- **O5r**: AC8 vẫn không đo được (không giá trị kỳ vọng, không budget key, thiếu domain `realtime_price`).

## 2. Bảng đóng/mở so với r1

| r1 | Nội dung | r2 | Bằng chứng |
|---|---|---|---|
| O1 | preferred semantics + blast radius + claim | **ĐÓNG một phần** | §2.4:152 "FILTER, khong reorder"; §3.1:195-206 liệt kê 11 call site; claim `origin/vnsc-claims:ROUTING-BY-STRENGTH-0121.json` có `service_ops/**` + `identity_access/**` (11 file). **Còn**: §2.4:160 nói `_normalize_supported_source` gọi `get_provider_chain(domain, ...)` nhưng hàm `vnbroker_adapter.py:446` không có tham số `domain`; không có bảng gán domain cho 11 call site. |
| O2 | matrix false-green + thiếu file | **ĐÓNG một phần** | §4.2:308-310 thêm `service_ops/tests/test_soc_tasks.py`, `test_vnbroker_console.py`, `test_vnbroker_batch_symbol_filter.py`; AC10:69 + §4.1 test 12 (`:295`) cho v2 explicit. **Còn**: §4.2 không nói matrix chạy ở chế độ nào; nếu legacy (TESTING default false, §2.4:165) thì AC7 vẫn không kiểm đường mới. |
| O3 | DNSE listing credential/endpoint | **ĐÓNG một phần** | §2.7:189, §3.10:276, AC5:64, AC12:71; SCOPE:42 thêm `identity_access/broker_credentials.py`; endpoint `get_instruments` đúng (`D:\Mujoco Projects\vnbroker\vnbroker\explorer\dnse\listing.py:94`). **Còn**: chưa nói rõ truyền `api_key/api_secret` vào constructor `Listing` (`vnbroker_adapter.py:1128-1130`); AC12 giả định thêm `allowed_purposes` là bắt buộc, nhưng resolver r1 hiện fallback common key (xem N5). |
| O4 | KBS-first latency | **ĐÓNG một phần** | §2.5:170-176 + AC11:70. **Còn**: §2.6:183 vẫn câu mâu thuẫn cũ ("empty ... nếu KBS primary fail và VCI fallback"); §2.5:173 nói "SOC `max_retries`" nhưng SOC max_retries không có consumer trong adapter (xem N2); AC11 không có ngưỡng latency. |
| O5 | AC8 đo được | **MỞ một phần (major)** | §4.3:322 thêm `intraday_tape_history` + corporate/listing (metrics domain ở §2.3:148); vẫn thiếu `realtime_price`, budget key và giá trị kỳ vọng (§4.3:316-330). |
| O6 | kill-switch test | **ĐÓNG** | AC10:69 + §4.1 test 12 `test_flag_kill_switch_legacy_path` (:295). |
| O7 | sub-bucket chia sẻ | **MỞ (minor)** | §2.3:135 ghi tape history budget `dnse` default, thực tế `dnse:trades` (`provider_budget.py:42`); không nhắc dùng chung với realtime. |
| O8 | citation sai | **MỞ (minor)** | §0#17 vẫn `ssi` (`provider_catalog.py:8-36` không có ssi); §3.2:221 vẫn `is_circuit_open(...)` (thực tế `_circuit_open_provider` :329 + `acquire_probe` :332); §3.7:257 vẫn "thêm circuit check" (đã có :1645,:1769). |
| O9 | quyết định đẩy auditor / 6 entrypoint | **MỞ (minor)** | §4.1:290 vẫn "cho 6 entrypoint" trong khi §2.3 có 10 dòng; §10:390 vẫn "tuy auditor". |
| O10 | tape/realtime chain semantics | **ĐÓNG một phần** | Tách 8 domain + §2.2 matrix. **Còn**: §3.3:230 hai lựa chọn credential (`realtime` hoặc purpose mới) chưa chốt; §3.6 không nói `fetch_realtime_price` có loop fallback hay chỉ phần tử đầu. |
| O11 | corporate_actions consumer | **MỞ (minor)** | §3.9:270 vẫn "circuit ... nếu wire; nếu không ghi CHUA WIRE"; ingest vẫn không gọi bảng (`ingest.py:152-164`). |
| O12 | 7 vs 12 domain strategy | **MỞ (minor)** | Nay 8 domain nhưng vẫn không ghi lý do loại depth/foreign/index/news (`DNSE_PRIMARY_STRATEGY_PLAN.md:162-175`). |
| O13 | runbook lệnh cụ thể | **MỞ (minor)** | §5:332-353 không đổi so với r1; §12.3 runbook có teardown (`STAGING_VPS_RUNBOOK.md:442-475`). |

## 3. Findings major còn sót
**O1r [MAJOR còn sót] Chưa gán `domain` cho 11 call site resolve/normalize ⇒ `get_provider_chain(domain, ...)` chưa implement được không đoán.**
- Plan: `§2.4:160` "`_normalize_supported_source` va cac candidate builder chuyen sang goi `get_provider_chain(domain, preferred=..., soc_config=...)`"; `§3.1:195-206` liệt kê 11 call site; `§3.1:216` "tat ca cac diem tren goi `get_provider_chain(domain, ...)`".
- Code: `_normalize_supported_source(source, *, fallback_to_config=True)` không có tham số `domain` (`vnbroker_adapter.py:446`); `_resolve_realtime_source(source)` cũng không (`:488-502`) nhưng phục vụ 6 nơi khác domain: realtime_price `:721`, price_board `:832`, `:951`, listing `:1124`, `:1170`, sync groups `:2150`. `_resolve_daily_history_source` `:505-535` (daily), `_build_intraday_source_candidates` `:199-210` (intraday).
- Không có bảng nào gán domain cho từng call site; `§2.3:132-143` không có `:2150` và không có caller console `_normalize_supported_source(None)`.
- Hệ quả: coder phải tự đoán domain cho `_resolve_realtime_source`; AC6 (domain isolation) và AC9 (explicit-source sanitizer) không có contract để viết test; test `service_ops/tests/test_vnbroker_console.py:82` không có giá trị kỳ vọng được định nghĩa.
- Cần đóng: thêm bảng `call site -> domain -> preferred co duoc giu? -> ket qua sanitize`; chốt đổi signature (thêm `domain`) hay giữ `_normalize_supported_source` legacy-only khi flag false và entrypoint gọi chain trực tiếp.

**O5r [MAJOR còn sót] AC8 vẫn không đo được: thiếu giá trị kỳ vọng + budget key + domain `realtime_price`.**
- Plan `§4.3:316-330`, `AC8:67`.
- `§4.3:322` domain set vẫn thiếu `realtime_price` dù `§2.3:139` map `fetch_realtime_price` → metrics `realtime_price` và code ghi thật (`vnbroker_adapter.py:741`).
- Không có budget key: key thật `{prefix}:budget:{bucket}` (`provider_budget.py:301-307`); dưới S4 cần kiểm `dnse:trades` (intraday + tape history), `dnse:meta` (company/financials nếu DNSE lọt — phải absent), `vci`, `kbs`, `dnse` (listing default). Không có mục nào trong §4.3.
- Không có expected value: AC8 chỉ "Verify routing ... bang metrics", nên B7 không thể kết luận PASS/FAIL. Cần ít nhất: `DNSE:intraday:success ≥ 1`; `DNSE:company:*` absent/0; nếu KBS bị block: `KBS:company:error` + `core:1:circuit:kbs:company` state open và `VCI:company:success` (fallback); `DNSE:listing:success` chỉ khi credential listing sẵn sàng; `intraday_tape_history` chỉ DNSE.
- Metrics `corporate_actions`/`listing`: đã có chỗ bổ sung (`§2.3:148`, SCOPE:41, AC8:322) — phần này ĐẠT.
- Cần đóng: §4.3 thành bảng `key -> ky vong -> lenh do`; thêm budget keys và `realtime_price`.

## 4. Findings mới do revision tạo ra (minor)

**N1 [MINOR] `§2.3:135` sai sub-bucket của tape history.**
- Plan ghi `intraday_tape_history / dnse (default, no new sub-bucket)`; thực tế `_DNSE_SUB_BUCKET['intraday_tape_history'] = 'trades'` (`provider_budget.py:42`) ⇒ bucket `dnse:trades`, dùng chung với `_fetch_intraday_frame` (domain `intraday`, `:39`). Seed `trades` = 120 rpm / burst 20 (`seed_provider_budget.py:28`).
- Đây là O7 chưa đóng, nay còn có bảng sai. Cần sửa bảng + ghi hành vi khi budget từ chối (rơi VCI, `vnbroker_adapter.py:347-349`) + case budget-denied vào AC2.

**N2 [MINOR] `§2.5:173` "SOC `max_retries`" không có consumer.**
- SOC có trường `max_retries` (`service_ops/domain_configs/vnbroker.py:163`), nhưng `vnbroker_adapter.py` không tham chiếu; retry thật đến từ `vnbroker/config.py:15` (`Config.RETRIES = 3`) của vnbroker 3.11.0. Câu này làm coder/ops tưởng chỉnh SOC là đổi được worst-case.
- Cần: sửa citation hoặc đề xuất truyền SOC vào vnbroker (ngoài scope S4 thì ghi rõ).

**N3 [MINOR] `§2.6:183` vẫn câu mâu thuẫn cũ; `§2.5:178` cross-ref sai.**
- `§2.6:183`: "roi ve DNSE (listing) hoac empty (company/financials neu KBS primary fail va VCI fallback)" — đã có VCI fallback thì không phải empty.
- `§2.5:178`: "Mau thuan §2.4 (KBS IP-block tu VPS)" nhưng KBS IP-block là §2.6; §2.4 nay là preferred config. §2.5 và §2.6 trùng nội dung.
- Cần: xóa câu cũ/gộp mục, định nghĩa rõ empty/partial của company/financials thì fallback hay dừng.

**N4 [MINOR] `§3.3:231` "Empty/exception tra [], record failure domain intraday_history" mâu thuẫn bất biến S2 "empty không mở circuit".**
- `§2.2:117,126` đúng là empty không mở circuit; code hiện ghi outcome `empty` (`vnbroker_adapter.py:1506-1515`, metric `:1591`). Ghi failure cho empty sẽ poison circuit.
- Cần: empty → record outcome empty; exception → failure; ghi rõ corporate actions rate-limited thì raise hay trả rỗng (`ingest.py:177-178` đang raise).

**N5 [MINOR] AC12/`§2.7:189` giả định `allowed_purposes` là điều kiện bắt buộc, nhưng resolver hiện fallback common key.**
- `get_system_broker_secrets` trả `None` khi purpose không nằm allowed (`identity_access/models.py:1044-1046`), nhưng `resolve_dnse_credentials` sau đó đọc row và dùng `cred.get_secrets()` dù purpose không allowed, chỉ cảnh báo (R1, `broker_credentials.py:51-69`). Khi code thêm `listing` vào `_VALID_PURPOSES` (`:12`), resolver có thể trả common credential ngay cả khi ops CHƯA thêm `allowed_purposes` ⇒ AC12 ("neu chua cau hinh, skip DNSE leg + log") không khớp thực tế.
- Ngoài ra `§3.10:276` chưa nói truyền `api_key/api_secret` vào constructor `Listing` (`vnbroker_adapter.py:1128-1130`); `DNSEListing` cần key (`D:\Mujoco Projects\vnbroker\vnbroker\explorer\dnse\listing.py:60-64`).
- Cần: chốt resolver strict cho listing hay giữ R1; nếu strict thì ops step bắt buộc; AC12 assert constructor args.

**N6 [MINOR] `§3.1:214` nói command pin VCI "khong nam trong repo runtime" là sai.**
- Thật: `market_data/management/commands/reanchor_provider_cohort.py:43`, `reanchor_all_to_provider.py:56`, `fill_missing_adj_close.py:35`, `backfill_adj_close_legacy.py:111` đều gọi `fetch_daily_history(source='VCI')` và nằm trong repo runtime (claim `market_data/**`).
- `§2.4:168` lại nói "command pin VCI se duoc sanitize (§3)" mâu thuẫn `§3.1:214`.
- Cần: liệt kê 4 command, quyết định sanitize/giữ (VCI là đầu daily chain nên filter không đổi hành vi), bỏ câu sai.

**N7 [MINOR] `§2.1:99` docstring còn mơ hồ reorder, trái `§2.4:152` FILTER.**
- `"""Tra chain da sanitize; table wins, config chi co the thu hep/thu tu hop le."""` — "thu tu hop le" dễ đọc là đổi thứ tự. Cần "chi thu hep provider (filter), khong doi thu tu".

**N8 [MINOR] Citation/đếm cũ vẫn chưa sửa.**
- `§0#17:31` vẫn ghi provider catalog có `ssi`; thực tế chỉ vci/kbs/dnse (`service_ops/provider_catalog.py:8-36`).
- `§3.2:221` vẫn `is_circuit_open(source, domain='realtime')`; thực tế `_circuit_open_provider` `:329` + `acquire_probe` `:332`.
- `§3.7:257` vẫn "Them circuit check"; đã có `acquire_probe` domain company `:1645`, financials `:1769`.
- `§4.1:290` vẫn "cho 6 entrypoint" trong khi `§2.3` có 10 dòng entrypoint.
- `§10:390` vẫn để quyết định "tuy auditor".

## 5. CHUA CHAY
- Test suite: `CHUA CHAY` — B3 r2 chỉ đọc plan/code; chưa có code mới của S4.
- Deploy/staging verify + p95 company (AC11): `CHUA CHAY` — thuộc B7.
- Kiểm KBS reachability từ VPS: `CHUA CHAY` — cần container staging; lệnh đề xuất `curl -sS -m 35 -o /dev/null -w '%{time_total}' <KBS URL>`.

## 6. Kết luận
NEED_REVISION (0 blocker · 2 major còn sót · 16 minor). Đóng O1r + O5r (hoặc coordinator/Owner waiver ghi rõ ai đóng ở stage nào) trước khi vào B6. Các minor (N1-N8, O2-O4, O9-O13) có thể đóng ở B6/B8 nếu được ghi trong consensus.