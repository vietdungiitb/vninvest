# PgBouncer connection-leak fix (staging 500s) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Chặn triệt để leak 1000 PgBouncer client-conn từ `core-worker-realtime-prefetch`, hết 500 ở `auth/me`, `identity/profile`, `alert-center/summary`.

**Architecture:** Giữ timeout từng symbol (provider từng treo 229s/shard) nhưng thay "1 executor/symbol, không shutdown" bằng 1 executor chung/shard + đóng Django connection trong worker thread; tách phần chạm DB ra khỏi thread; recycle worker process định kỳ; thêm giám sát pool.

**Tech Stack:** Django ORM, Celery prefork, PgBouncer (transaction mode), `concurrent.futures`.

**Spec:** `docs/VPS_STAGING_PGBOUNCER_DIAG_20261208.md` (root cause + bằng chứng VPS).

## Global Constraints

- Staging chạy sau PgBouncer transaction-mode: giữ `CORE_DB_CONN_MAX_AGE=0`, không bật persistent conn.
- Không thêm dependency mới; không đổi queue topology (`queue_policy.py`).
- Mọi thay đổi compose/env staging chỉ tồn tại trên VPS `/opt/vninvest` (repo local không có `docker-compose.{prod,staging}.yml`) — bước ops ghi rõ file và giá trị.
- Chạy test từ `packages/core/backend`: `python manage.py test market_serving.tests.test_realtime_prefetch`.

## Review Focus

- Symbol fetch treo (provider retry/DNS) vẫn phải timeout ~5s, không treo shard — test ở Task 2 (đặc biệt `test_shard_slow_symbol_timeout`, shutdown `wait=False, cancel_futures=True`).
- Shard rỗng / cache universe miss vẫn trả `shard_empty`, không crash — test ở Task 1/2 (`test_shard_empty_no_crash`).
- Beat 3s/scheduler dedup/offhours behavior giữ nguyên — 14 test cũ phải xanh (regression gate 17).
- Thread worker không được giữ Django connection sau task — test ở Task 1/2 (`test_shard_closes_db_connections`, wrapper cleanup).
- Worker recycle (`max-tasks-per-child`) không giết task đang chạy giữa chừng — Celery thay process sau khi task xong, verify ở Task 4; áp dụng đúng command thực tế sau khi inspect VPS.

---

### Task 0: Giảm đau trên VPS staging (ops, không code)

**Files:** (không sửa code) — chạy lệnh trên VPS `root@14.225.255.47`, workdir `/opt/vninvest`.

- [ ] **Step 1: Restart pool + worker leak + beat crash-loop**

Run: `docker restart vninvest-pgbouncer vninvest-core-worker-realtime-prefetch vninvest-core-beat`
Expected: cả 3 container `Up`, PgBouncer FD về thấp:
Run: `timeout 15 docker exec vninvest-pgbouncer sh -c "ls /proc/1/fd | wc -l"`
Expected: số < 50 (thay vì 1018 như lúc chẩn đoán).

- [ ] **Step 2: Verify hết 500**

Run: `bash scripts/deploy-staging.sh --verify` (trên VPS)
Expected: exit 0; `GET /api/health/` 200; không còn `max_client_conn` trong
`docker logs --tail 50 vninvest-core-api`.

- [ ] **Step 3: Ghi nhận baseline pool**

Run: `timeout 15 docker exec vninvest-pgbouncer sh -c "ls /proc/1/fd | wc -l"` sau 10 phút phiên giao dịch.
Expected: ổn định < 200. Nếu lại leo thang → sang Task 1-2 ngay (leak chưa fix trong code).

**Interfaces:** Produces: staging sạch 500 để các task sau verify.

---

### Task 1: Fail-before test — executor và connection bị leak

**Files:**
- Test: `packages/core/backend/src/market_serving/tests/test_realtime_prefetch.py` (thêm class mới, không sửa test cũ)

**Interfaces:**
- Consumes: `prefetch_realtime_ticker_shard.run(tier, shard_id)` signature hiện tại.
- Produces: 3 test đỏ làm chuẩn cho Task 2 (baseline test cũ = 14; regression gate = 14 cũ + 3 mới = 17).

- [ ] **Step 1: Viết test đếm executor**

```python
def test_shard_uses_single_shared_executor(self):
    # 5 symbols -> đúng 1 ThreadPoolExecutor được tạo và đã shutdown
```

Patch `concurrent.futures.ThreadPoolExecutor` bằng wrapper đếm instance + ghi nhận `shutdown()`; mock `fetch_realtime_price` trả dict tối thiểu; set cache `realtime:shard:hot:0` = 5 symbols. Assert: số instance == 1 và `shutdown_called` True.

- [ ] **Step 2: Chạy test, xác nhận FAIL**

Run: `python manage.py test market_serving.tests.test_realtime_prefetch -v`
Expected: FAIL (code hiện tại tạo 5 executor, không shutdown cái nào ở đường success).

- [ ] **Step 3: Viết test connection được đóng sau shard**

```python
def test_shard_closes_db_connections(self):
    # sau prefetch_realtime_ticker_shard.run: django.db.connections.close_all đã được gọi
```

Patch `django.db.connections.close_all`, chạy shard như trên. Assert: được gọi ≥ 1 lần.

- [ ] **Step 4: Viết test shard rỗng không crash**

```python
def test_shard_empty_no_crash(self):
    # cache realtime:shard:hot:0 = [] -> task trả về an toàn, không crash
```

Set cache `realtime:shard:hot:0 = []` (không mock fetch). Assert: `status == 'ok'`, `reason == 'shard_empty'`, không raise.

- [ ] **Step 5: Chạy 3 test mới, xác nhận FAIL/đỏ đúng chỗ**

Expected: `test_shard_uses_single_shared_executor` FAIL (5 executor, không shutdown); `test_shard_closes_db_connections` FAIL (`close_all` chưa được gọi). `test_shard_empty_no_crash` có thể PASS trên code hiện tại (hành vi đã đúng) — vẫn giữ làm pin hành vi; gate cuối cùng tính đủ 3 test mới.

- [ ] **Step 6: Commit test đỏ**

```bash
git add packages/core/backend/src/market_serving/tests/test_realtime_prefetch.py
git commit -m "test: prove prefetch shard leaks executors and DB connections"
```

---

### Task 2: Fix leak — 1 executor/shard + vệ sinh connection

**Files:**
- Modify: `packages/core/backend/src/market_serving/realtime_prefetch.py:164-181` (`_fetch_with_timeout`), `:482-615` (`prefetch_realtime_ticker_shard`)
- Test: cùng file test Task 1 + toàn bộ test cũ phải xanh

**Interfaces:**
- Consumes: 3 test đỏ Task 1; `fetch_realtime_price(symbol, **kwargs)` giữ nguyên signature.
- Produces: `_fetch_with_timeout(fetch_fn, symbol, timeout, executor)` nhận executor dùng chung; shard tự quản 1 executor và đóng connection trong `finally`; worker thread tự đóng DB conn.
- New helper (module-level, chỉ dùng trong shard): `_run_fetch_with_db_cleanup(fetch_fn, symbol, **kwargs)` — wrapper chạy trong worker thread.

- [ ] **Step 1: Sửa `_fetch_with_timeout(fetch_fn, symbol, timeout, executor)` nhận executor ngoài, không tự tạo**

Xóa `ThreadPoolExecutor(...)` trong hàm. Caller tạo 1 executor cho cả shard:
`ThreadPoolExecutor(max_workers=_read_int_env('TICKER_SHARD_MAX_WORKERS', 16), thread_name_prefix=...)`,
dùng `try/finally: executor.shutdown(wait=False, cancel_futures=True)` (KHÔNG `wait=True` — orphan thread fetch treo 30s sẽ treo shard và fail `test_shard_slow_symbol_timeout`).

Trong nhánh timeout (`future` không xong trong `timeout`): KHÔNG shutdown executor chung, chỉ `return (None, True)`. Orphan thread sẽ tự đóng DB conn trong `finally` riêng của nó (Step 2).

- [ ] **Step 2: Thêm wrapper `_run_fetch_with_db_cleanup(fetch_fn, symbol, **kwargs)` để chạy trong worker thread**

```python
def _run_fetch_with_db_cleanup(fetch_fn, symbol, **kwargs):
    close_old_connections()
    try:
        return fetch_fn(symbol, **kwargs)
    finally:
        connections.close_all()
```

`close_old_connections()` gọi trước khi chạm ORM; `connections.close_all()` trong `finally` đảm bảo thread-local Django conn được đóng kể cả khi timeout/orphan. Lý do: `fetch_realtime_price` chạm ORM gián tiếp qua `vnbroker_provider_health` (`vnbroker_provider_health.py:76-79,101,127,140,152,175`) và `VnbrokerRuntimeConfig` (`vnbroker_adapter.py:238-241`). Submit qua executor: `executor.submit(_run_fetch_with_db_cleanup, fetch_fn, symbol, **kwargs)`.

- [ ] **Step 3: Đóng connection của main thread trong `finally` của shard task**

Thêm `from django.db import connections, close_old_connections` (hoặc import tương đương) + `finally: connections.close_all()` quanh thân `prefetch_realtime_ticker_shard` (giữ nguyên return dict hiện tại).

- [ ] **Step 4: Chạy 3 test Task 1, xác nhận PASS**

Run: `python manage.py test market_serving.tests.test_realtime_prefetch -v`
Expected: 3 test mới PASS.

- [ ] **Step 5: Chạy toàn bộ test cũ (regression gate = 14 cũ + 3 mới = 17)**

Expected: 14 test cũ PASS, đặc biệt `test_shard_slow_symbol_timeout` (2 symbols × 5s timeout, xong < 20s — executor chung vẫn chạy song song nên giữ được bound này; `shutdown(wait=False, cancel_futures=True)` không block shard khi có orphan).

- [ ] **Step 6: Commit**

```bash
git add packages/core/backend/src/market_serving/realtime_prefetch.py packages/core/backend/src/market_serving/tests/test_realtime_prefetch.py
git commit -m "fix: bound prefetch shard threads and close DB connections"
```

---

### Task 3: Giảm số query DB/symbol (tách khỏi thread) — optional nhưng nên làm

**Files:**
- Modify: `packages/core/backend/src/market_serving/realtime_prefetch.py` (`prefetch_realtime_ticker_shard`)
- Modify (nếu cần): `packages/core/backend/src/market_serving/realtime_prefetch.py` — preload provider config/source ở main thread, truyền vào fetch qua kwargs
- Test: thêm vào `test_realtime_prefetch.py`

**Interfaces:**
- Consumes: shard task sau Task 2.
- Produces: số query/symbol giảm ở phần resolve config/source (1 lần/shard thay vì mỗi symbol); test `assertNumQueries` pin hành vi.

- [ ] **Step 1: Viết test đếm query cho 1 shard nhỏ**

```python
def test_shard_bounded_queries_per_symbol(self):
    # shard 3 symbols, fetch mocked: tổng query DB của task không tăng theo số symbol ở phần config/source
```

Dùng `assertNumQueries` (hoặc `CaptureQueriesContext`) quanh `prefetch_realtime_ticker_shard.run`, mock `fetch_realtime_price` pure (không chạm DB). Assert: tổng query ≤ hằng số + O(symbols) chỉ ở `ref_map` batch duy nhất (`:518-525` đã batch 1 query).

- [ ] **Step 2: Chạy, xác nhận FAIL** (hiện tại resolve config/source query mỗi symbol).

- [ ] **Step 3: Implement — preload provider config/source only ở main thread, truyền kết quả vào fetch**

Cách nhỏ nhất: trong shard task, gọi `get_soc_vnbroker_config()` / `get_active_config()` 1 lần trước vòng lặp; truyền `source` đã resolve vào `fetch_realtime_price(symbol, source=...)` (param `source` đã tồn tại, `vnbroker_adapter.py:526`). Không đổi signature public của task.

**GHI RÕ (không làm):** không preload circuit state. Circuit đổi sau mỗi symbol qua `record_provider_success` / `record_provider_failure`, nên preload sẽ làm stale state trong cùng shard. Phần circuit vẫn để per-symbol như hiện tại.

- [ ] **Step 4: Chạy test PASS + regression xanh; Commit**

Task này reviewer có thể reject độc lập mà không ảnh hưởng Task 2 (ghi rõ trong commit riêng).

---

### Task 4: Hardening vận hành staging (env + giám sát, không đụng logic)

**Files:**
- VPS-only: `/opt/vninvest/compose.staging.env` (thêm `CELERY_MAX_TASKS_PER_CHILD` cho prefetch worker nếu entrypoint đọc env)
- VPS-only (nếu cần): file compose/command override cho service `vninvest-core-worker-realtime-prefetch` trên `/opt/vninvest`
- Modify: `scripts/deploy-staging.sh` — thêm check số FD PgBouncer vào `verify()` (ngưỡng warn > 500)

**Interfaces:**
- Consumes: Task 2 đã deploy.
- Produces: worker tự recycle; verify script phát hiện sớm leak tái diễn.

- [ ] **Step 1: SSH VPS verify command thực tế của prefetch worker TRƯỚC khi đặt MAX_TASKS**

Run trên VPS (trước khi sửa env/compose):
`docker inspect vninvest-core-worker-realtime-prefetch --format '{{json .Config.Cmd}} {{json .Config.Entrypoint}}'`
và kiểm tra file compose/service thực tế đang dùng (`docker inspect ... --format '{{index .Config.Labels "com.docker.compose.project.config_files"}}'` hoặc xem `/opt/vninvest/docker-compose*.yml`).

Expected: xác định worker đang chạy qua entrypoint (đọc `CELERY_MAX_TASKS_PER_CHILD` như `entrypoint.sh:60-64`) hay chạy direct `celery ... worker` command.

- [ ] **Step 2: Đặt `CELERY_MAX_TASKS_PER_CHILD=50` đúng chỗ theo kết quả Step 1**

- Nếu dùng entrypoint đọc env: thêm `CELERY_MAX_TASKS_PER_CHILD=50` trong `compose.staging.env` (VPS) cho service prefetch.
- Nếu worker chạy direct celery command (không qua entrypoint/env đó): sửa command của service prefetch thêm `--max-tasks-per-child=50` (trong compose file trên VPS). Không chỉ set env trong trường hợp này.

Recycle process = lớp bảo hiểm cuối nếu còn rò rỉ nhỏ. Redeploy worker: `docker compose ... up -d core-worker-realtime-prefetch`.

- [ ] **Step 3: Thêm check FD PgBouncer vào `verify()` trong `scripts/deploy-staging.sh`**

```bash
fds=$(timeout 15 docker exec vninvest-pgbouncer sh -c "ls /proc/1/fd | wc -l")
[ "$fds" -gt 500 ] && warn "pgbouncer FD=$fds — nguy cơ leak tái diễn" || ok "pgbouncer FD=$fds"
```

- [ ] **Step 4: Verify trên VPS**

Run: `bash scripts/deploy-staging.sh --verify` → exit 0, FD thấp, beat hết crash-loop
(`docker inspect vninvest-core-beat --format '{{.RestartCount}}'` không tăng sau 10 phút).

- [ ] **Step 5: Commit (phần script)**

```bash
git add scripts/deploy-staging.sh
git commit -m "ops: warn on pgbouncer FD growth in staging verify"
```

---

### Task 5: Deploy + kiểm chứng trong phiên giao dịch

**Files:** không sửa code — runbook thực thi trên VPS.

- [ ] **Step 1: Deploy code Task 2 (+3 nếu làm) lên staging**

Run trên VPS: `bash scripts/deploy-staging.sh`
Expected: build ok, verify exit 0.

- [ ] **Step 2: Soak-test 1 phiên (08:30–15:30 ICT, T2–T6)**

Theo dõi: FD PgBouncer mỗi 30 phút (giữ < 200), `core-api` không còn `max_client_conn`,
beat `RestartCount` đứng yên, `alert-center/summary` trả 200 trên browser.

- [ ] **Step 3: Đóng biên bản**

Cập nhật `docs/VPS_STAGING_PGBOUNCER_DIAG_20261208.md`: thêm mục "Đã fix" + số liệu sau deploy.
Expected: doc phản ánh trạng thái cuối, không còn là chẩn đoán mở.

---

## Self-Review

1. **Spec coverage:** chẩn đoán có 3 ý — (a) leak executor/conn → Task 1+2; (b) 401 entitlement lành tính → không task (đúng, không phải bug); (c) beat crash-loop là nạn nhân → Task 0+4 verify đứng yên. Đủ.
2. **Step scan:** mỗi step 1 hành động + kết quả check được; không có code body thừa (implementer tự viết body từ signature + test).
3. **Type consistency:** `prefetch_realtime_ticker_shard.run(tier, shard_id)` dùng nhất quán; `_fetch_with_timeout` đổi signature trong cùng Task 2 (không task nào khác gọi nó — grep chỉ 1 call site `:551`).
4. **Review Focus:** 5 dòng trên, mỗi dòng có test hoặc bước verify sở hữu (timeout→Task 2 Step 4; shard rỗng→Task 2; beat/scheduler→test cũ; conn đóng→Task 1 test 2; recycle an toàn→Task 4 Step 3).
5. **Proportion:** plan ngắn hơn code nó mô tả (không chép body hàm), chỉ pin signature + assertion + lệnh verify.

## Self-Review (vòng 2)

1. **Spec coverage — PASS.** Đủ 6 fix auditor: (1) shutdown `wait=False,cancel_futures=True` + timeout nhánh không shutdown + orphan tự cleanup → Task 2 Step 1-2; (2) wrapper tên chính xác `_run_fetch_with_db_cleanup` (close_old_connections trước, try fetch, finally close_all) + main-thread finally giữ → Task 2 Step 2-3; (3) baseline 14, gate 14+3=17 → Task 1 header, Task 2 Step 5; (4) test đỏ thứ 3 `test_shard_empty_no_crash` (cache rỗng, status ok, reason shard_empty, no crash) → Task 1 Step 4; (5) SSH inspect command thực tế trước khi đặt MAX_TASKS, nếu direct celery thì sửa command không chỉ env → Task 4 Step 1-2; (6) preload chỉ config/source (`get_soc_vnbroker_config`/`get_active_config`), ghi rõ KHÔNG preload circuit (đổi sau mỗi symbol qua record_provider_success/failure) → Task 3 Step 3. Không thêm ý ngoài spec/auditor.
2. **Step scan — PASS.** Mỗi step 1 hành động + kết quả check; body chỉ có signature/wrapper tối thiểu cần pin tên + thứ tự cleanup (quyết định auditor), không chép toàn bộ implementation.
3. **Type consistency — PASS.** `prefetch_realtime_ticker_shard.run(tier, shard_id)` giữ nguyên; `_fetch_with_timeout(fetch_fn, symbol, timeout, executor)` nhất quán; `_run_fetch_with_db_cleanup(fetch_fn, symbol, **kwargs)` tên/param khớp chỗ submit; `fetch_realtime_price(symbol, source=...)` dùng param đã có.
4. **Review Focus — PASS.** 5 dòng đều có owner test/verify: timeout/shutdown wait=False → Task 2 Step 5 + `test_shard_slow_symbol_timeout`; shard rỗng → `test_shard_empty_no_crash`; 14 cũ xanh gate 17 → Task 2 Step 5; conn đóng main+worker → `test_shard_closes_db_connections` + wrapper; recycle đúng command thực tế → Task 4 Step 1/4.
5. **Proportion — PASS.** Plan vẫn là quyết định + signature + assertion + lệnh verify; không transcript code, chỉ thêm đúng phần auditor yêu cầu pin.
