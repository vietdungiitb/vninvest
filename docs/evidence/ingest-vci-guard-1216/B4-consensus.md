# B4 CONSENSUS — INGEST-VCI-GUARD-1216

> Ngày: 2026-12-16 · Coordinator: `opencode-go/muse-ember-1.1-free`
> Planner: `opencode-go/beam-contributor#max` · Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available)
> Auditors (độc lập theo provider/slot, Owner directive 2026-12-16): `opencode/subq-savant-1.4-free#max`, `opencode-go/subq-savant-1.4-free#max`

## Verdict B3

| Vòng | Auditor | Verdict | File | Commit |
|---|---|---|---|---|
| 1 | subq-go | NEED_REVISION (O1-O6) | `B3-subq-go.md` | `54eea18bf` |
| 1 | subq | NEED_REVISION (O1-O8) | `B3-subq.md` | `c33143934` |
| 2 | subq-go | AGREE + reservations Minor | `B3-subq-go-r2.md` | `e3d734872` |
| 2 | subq | AGREE + R1-R10 (9 Minor mới) | `B3-subq-r2.md` | `49d0ad3fd` |

Plan được audit: gốc `76a18a658` -> revision vòng 1 `5d0d5d7f4` -> errata B4 (commit này).
Cổng B4 -> B6: **ĐẠT** (2x AGREE, 0 Major/blocker mở).

## Quyết định theo reservation (giao người đóng)

### Coordinator đóng ngay ở errata plan này
- Citation L-T01 §6 sửa về `tooling-traps.md:44` (không lẫn L-T02 :66 / L-F04).
- DoD sửa mâu thuẫn: "AC1-AC8 pass" -> AC1-AC5, AC7, AC8 pass; AC6 theo falsifiable rule; AC5 ghi rõ ngoại trừ 4 failure pre-existing đã đối chứng.

### Coder đóng ở B6 (code + test)
- Legacy command snippet §7.4: bổ sung import `logging`/`time` nếu file chưa có (tự kiểm file thật trước khi chép snippet).
- Budget param phải được truyền qua đường thật `_fetch_and_upsert_bucket -> _fetch_daily_history_with_retry` (ghi rõ trong SCOPE khi code); test budget phải assert **decrement** của `remaining`, không chỉ kiểm `remaining=0.0` đầu vào; xử lý budget cạn (sleep 0) phải có assert rõ ràng.
- AC7: thêm test assert trạng thái top-level failed (BackfillExecutionRun/ServiceRunLog) khi SoftTimeLimitExceeded lan truyền — không chỉ assert propagates ở bucket.
- SCOPE/Sửa đúng vị trí re-raise: `except SoftTimeLimitExceeded: raise` đặt trước `except Exception` ở cả 2 chỗ (bucket + thread runner); ghi đúng dòng khi code.
- Phrase classifier `'code 429'`: giữ nguyên theo plan được audit, nhưng test âm `'code 4290'`/port dạng số phải vẫn không match (kiểm trong test âm sẵn có).

### Coder đóng ở B7 (evidence)
- Baseline RED: lưu log RED vào `gates.md` là bắt buộc (tên test + failure + exit), không chỉ nêu kỳ vọng.
- Ghi chú metric circuit-cascade/queue-wait vào gates.md nếu đo được; không đặt ngưỡng mới ngoài AC.

### Coordinator đóng sau merge (cửa sổ ops AC6)
- AC6 chỉ kết luận khi có 418/429 thật trên staging sau deploy (kèm `health.json` so commit); ngược lại ghi CHƯA CHẠY + lý do. Không tuyên bố PASS thay.

## Lưu ý thi hành đã thống nhất

- Push nhánh: waiver `SKIP_PRE_PUSH_GATE=1` (kill-switch chính thức) như slice trước, bằng chứng đo trên máy chính ghi vào evidence/PR body/ledger; không dùng cho merge.
- BE test chỉ trên VPS staging bằng image `vninvest-core-api:cutover`, DB tạm riêng, teardown `DROP ... WITH (FORCE)`; dọn DB/worktree tạm kể cả khi đỏ.
- Merge qua PR (`gh pr create` trực tiếp theo L-M06 vì `agent-pr.ps1` hỏng cú pháp), merge-commit (không squash).
