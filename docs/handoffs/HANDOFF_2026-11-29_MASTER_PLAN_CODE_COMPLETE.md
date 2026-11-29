# HANDOFF CUỐI — Master Plan S0–S6 + CVD Phase 2 C1–C4: CODE-COMPLETE

- **Ngày:** 2026-11-29 · **Repo:** `vninvest` · **Base:** `origin/dev @ fd47107f3`
- **Trạng thái:** `code-complete, chưa deploy staging, chưa chạy recovery/backfill thật` (Q2/Q8).
- **Tài liệu nền:** `docs/PLAN_MARKET_DATA_INTEGRITY_1127.md` REV.3 · `docs/CVD_PROGRAM_SUPERVISION_TRACKER_20261128.md` · `docs/PLAN_CVD_PHASE2_TV_PARITY_AND_COVERAGE_20261128.md` REV.2 · `docs/handoffs/HANDOFF_2026-11-28_MARKET_DATA_INTEGRITY_S0_S5.md`.

## 1. Các PR đã merge (tất cả)

| Chương trình | Slice | PR | Entry |
|---|---|---|---|
| Market Data Integrity | S0 plan/audit/consensus | #586 | 691 |
| | S1 IntradayBar | #591 | 692 |
| | S2 Auction isolation | #596 | 693 |
| | S3 Tick dedup | #600 | 694 |
| | S5 Market CVD SSOT | #609 | 695 |
| | Handoff tạm dừng | #610 / #611 (main) | 696 |
| | S4 Recovery command | #624 | 697 |
| | S6 Reconciliation | #627 | 698 |
| | Doc TV analysis REV.2 | #629 | 701 |
| CVD Phase 2 | C1 True coverage | #631 | 702 |
| | C2 CVD Candles | #635 | 707 |
| | C3 Anchor + Analytics | #637 | 709 |
| | C4 FE dual-mode | #640 | 712 |

**Gates cuối trên `origin/dev`:** `check-multi-agent` exit 0 · `check-system-design --check` SACH · `pre-push-gate` 36 PASS / 0 SKIP / 0 FAIL.

## 2. Bằng chứng

- `docs/evidence/market-data-integrity/{s1-gates.md,S1_REAUDIT.md,s2-gates.md,S2_REAUDIT.md,s3-gates.md,S3_REAUDIT*.md,s4-gates.md,S4_REAUDIT.md,s5-gates.md,S5_REAUDIT*.md,s6-gates.md,S6_REAUDIT*.md}`
- `docs/evidence/cvd-tv-upgrade/{ANALYSIS_TV_CVD_AND_STAGING_GROUNDTRUTH_20261128.md,SUPERVISORY_REVIEW_S5_M05_20261128.md,AUDIT_PLAN_CVD_PHASE2_20261128.md,CONSENSUS_CVD_PHASE2_20261128.md,C1_REAUDIT*.md,c1-gates.md,C2_REAUDIT.md,c2-gates.md,C3_REAUDIT*.md,c3-gates.md,C4_REAUDIT*.md,c4-gates.md}`
- Mọi test chạy trên **VPS staging DB tạm** (`14.225.255.47`, runbook §12.3), dọn sau mỗi lần. FE Vitest 5/5. Không đụng dữ liệu staging thật (Q2).

## 3. Điều đã đóng

- 6 bất biến `I-1..I-6`, 4 tầng Medallion, 10 REQ `REQ-BE-M01..M10`.
- G-1: S5 chạy trước S4 → backfill 1 lần phục hồi 3 bảng.
- Owner Q1–Q9 + Q-C1..Q-C5 + N-F4 (adj_close SSOT cho analytics) đều đã chốt bằng văn bản.
- Mọi blocker do auditor phát hiện (duplicate migration, false-green fail-before, KeyError history, I-2 lệch ngày, 1W nhãn sai, analytics dead-code) đều sửa trước merge.

## 4. CÒN LẠI — next steps cho phiên sau

| Việc | Trạng thái | Owner |
|---|---|---|
| Deploy staging `bash scripts/deploy-staging.sh --verify` | **CHƯA CHẠY** (Q8) | Coordinator |
| Probe read-only `/bars/`, `/session-facts/cvd/?metric=market`, `/realtime/whale-feed/` | **CHƯA CHẠY** | Coordinator |
| Chạy `recover_whale_auction_canonical --dry-run` trên staging: snapshot 4 bảng → canary VIC/FPT/VNM → Owner duyệt → mới `--execute` | **KHÓA Q2** | Owner |
| Chạy beat reconciliation 15:15 ICT thật + đối soát VN30 | **CHƯA CHẠY** | Owner |
| Full regression BE/FE suite (image staging thiếu module `vninvest_core.utils.encryption`) | **CHƯA CHẠY** | Coordinator |
| Nợ kỹ thuật: path ticks-only scheduler, migration `0007` vẫn 200M, raw IntradayBar khung 1h, N+1 query OHLC | ticket riêng | Team |

## 5. Nguyên tắc khi tiếp tục

- Không commit thẳng `dev`/`main`; claim trước code; 1 slice = 1 branch + 1 PR; re-audit độc lập; ghi `CHƯA CHẠY` thay vì báo PASS giả.
- Mọi thay đổi migration do `makemigrations` sinh; regenerate docs/system-design bằng tool, không hạ gate.
- Dùng adj_close SSOT cho mọi nguồn giá (`market_data.pricing.effective_ohlc` / `effective_close`).

**Next-session owner:** coordinator vninvest BE. Phiên này chỉ ghi handoff — không sửa code, không đụng staging.
