# Control-byte evidence (W-D bounded exception)
Worktree: D:\Mujoco Projects\vninvest-wt-audit-dev @ 4055fcb5c
Scan: bytes < 0x20 excluding \t\r\n. Total 27 bytes across 14 lines.

230|0x1b (1)
246|0x1b (1)
248|0x07 (1)
262|0x08 (1)
612|0x0b (1)
637|0x0c (1)
789|0x08,0x0b (2)
1116|0x00 (1)
1199|0x07,0x0c,0x07,0x0c,0x07,0x07,0x0b (7)
1201|0x0b,0x0b,0x0b,0x0b (4)
1202|0x0b,0x0b,0x0b,0x0c (4)
1228|0x0c (1)
1231|0x0c (1)
1634|0x0c (1)

Malformed rows (bounded same exception):
2071: missing closing backtick on agent and branch (`broker-config-r1 / `feat/broker-config-r1) - restore closing backticks only.
2072: missing closing backtick on agent and branch (`broker-config-r1 / `feat/broker-config-r1) - restore closing backticks only.

Note: restore intended character (e.g. 0x0c+'eat'->'feat', 0x0b+'ninvest'->'vninvest', 0x08+'illing'->'billing', 0x07+'dmin'->'admin', 0x1b before commit hash -> '(' as in original pattern, 0x00 before '4e7d1709' -> remove NUL). Verify each line against git blame/original meaning; do not invent text.
