# Free pool probe lần 3 — 2026-12-21 (sau khi Owner connect lại Hotspot Shield)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Egress IP:** `117.4.93.210` → **`64.40.156.59`** (đo bằng api.ipify.org trước/sau khi Owner connect lại VPN; agent không tự xoay được vì DeskDive không có trong catalog phiên này và UWP Hotspot Shield bị cloaked với UIA/taskbar click).
- **Live API:** 36 chat models, **13 free** (không đổi so với trước).
- **Không probe đợt này:** `opencode-go/subq-savant-1.4-free` + `opencode-go/iceman-contributor-free` — đang chạy việc thật (live-fix S3 / hoàn thiện S9), liveness đã có bằng chứng từ dispatch đang chạy.

| Model | Verdict | Evidence |
|---|---|---|
| `opencode-go/beam-contributor` | OK | `PROBE-OK opencode-go/beam-contributor` (ses_d6944ea5effeFm1ul8Ou4Ido84) |
| `opencode/deepseek-v4.1-flash-free` | OK (hồi sau đổi IP) | `PROBE-OK opencode/deepseek-v4.1-flash-free` (ses_d6944ea59ffe2hvFpT7GX4k57K) |
| `opencode/muse-ember-1.1-free` | OK (hồi sau đổi IP) | `PROBE-OK opencode/muse-ember-1.1-free` (ses_d6944ea21fferLPYEyCHXrtXkx) |
| `opencode/subq-savant-1.4-free` | OK | `PROBE-OK opencode/subq-savant-1.4-free` (ses_d6944ea1cffe3wKmfXAqWTFReQ) |
| `opencode/iceman-free` | OK | `PROBE-OK opencode/iceman-free` (ses_d6944e805ffe3s0MF2NpilZifz) |
| `opencode/big-pickle` | OK | `PROBE-OK opencode/big-pickle` (ses_d6944e7dcffem1tp6FmBFDZaqj) |
| `opencode/nemotron-3.5-super-vl-free` | OK | `PROBE-OK opencode/nemotron-3.5-super-vl-free` (ses_d6944e7ffffe5L34Kzbh7D31iS) |
| `opencode/mimo-v2.6-flash-free` | OK | `PROBE-OK opencode/mimo-v2.6-flash-free` (ses_d6944e7edffeNVsCi6VlYUISx5) |
| `opencode/hy4-flash-free` | OK | `PROBE-OK opencode/hy4-flash-free` (ses_d6944e80effeeUbvEb3r0uVl7P) |
| `opencode/nemotron-3.5-lightning-free` | OK — vẫn NGOÀI rotation theo chỉ đạo Owner giai đoạn này | `PROBE-OK opencode/nemotron-3.5-lightning-free` (ses_d6944e7e3ffeOdQ8lukbQ6Dtha) |
| `opencode/flint-v1.1-free` | UNAVAILABLE (400 token count 265962 > 262144 — cấu trúc, lặp lại cả 3 account/IP) | ses_d6944e817ffeeaU9rPWdUTFqn8 |

## Pool sau probe 3 — phân vai theo chỉ đạo Owner mới nhất (21/12)

- **Planner:** `opencode-go/subq-savant-1.4-free#max` (đang chạy việc thật)
- **Worker/coder:** `opencode/muse-ember-1.1-free#max` (vừa hồi phục — probe OK đợt này)
- **Auditor 1:** `opencode/subq-savant-1.4-free#max`
- **Auditor 2:** `opencode-go/beam-contributor#max`
- **Dự trữ (thay thế ngay khi rate-limit):** `opencode-go/iceman-contributor-free` (đang chạy việc thật), `opencode/iceman-free`
- **Xoay vòng việc phụ:** `opencode/deepseek-v4.1-flash-free#max`, `opencode/hy4-flash-free#high`, `opencode/nemotron-3.5-super-vl-free#xhigh`, `opencode/mimo-v2.6-flash-free`, `opencode/big-pickle`
- **Ngoài rotation:** `lightning` (Owner loại giai đoạn này dù probe OK), `flint` (unavailable cấu trúc — chỉ là slot khẩn cấp cuối cùng theo phương án xấu nhất của Owner, phải probe lại trước mỗi lần dùng)

## Worst-case pool (Owner định nghĩa 20/12)

2 subq + beam + 2 iceman + flint — chỉ kích hoạt khi mọi model khác đều rate-limit; flint khi đó vẫn phải qua probe 1 dòng trước dispatch thật.

## Contradictions vs probe lần 2

| Model | Trước đổi IP | Sau đổi IP |
|---|---|---|
| `muse-ember@opencode` | LIMITED (chết cả khi dispatch lẫn probe, nhiều lần) | OK |
| `deepseek` | LIMITED (chết giữa B8 S6/S3) | OK |
| `hy4` / `mimo` / `nemotron-super` | LIMITED từng đợt trong phiên 19/12 | OK |
| `flint` | UNAVAILABLE (token/context) | UNAVAILABLE y hệt — không liên quan IP/quota |
| Tổng free | 13 | 13 |

Kết luận: đợt chết quota diện rộng trên provider `opencode` có thành phần theo IP/account dùng chung — đổi IP qua VPN đã hồi phục phần lớn slot. Giới hạn vẫn có thể theo account nên probe OK không đảm bảo quota đủ cho việc nặng.

## Bổ sung 22/12 — xoay IP lần 2 qua DeskDive (agent tự làm)

- DeskDive trở lại catalog; dùng semantic focus đưa Hotspot Shield lên trước → Stop (IP về `117.4.93.210`) → Connect (IP mới **`64.40.156.7`**, trước đó `64.40.156.59`) — đổi IP thật trong cùng dải /24.
- Sau đổi IP, các slot opencode vừa chết trong phiên 21/12 đều hồi: probe lại `muse-ember@opencode`, `deepseek`, `hy4`, `nemotron-super`, `mimo` — **cả 5 PROBE-OK**.
- Lưu ý phân vai: Owner đã chỉ đạo **bỏ `muse-ember@opencode` khỏi pool** (dễ rate-limit làm chết cả pool) và **worker mặc định = `hy4`** — muse-oc dù sống lại vẫn KHÔNG được đưa lại vào rotation nếu chưa có chỉ đạo mới của Owner.
- Bài học: "OpenCode Go is active" / quota theo IP dùng chung là lỗi tuyến theo egress — xoay IP qua VPN là biện pháp hồi phục hiệu quả, nhưng DeskDive cần có trong catalog (phiên bị restart có thể làm mất namespace này).
