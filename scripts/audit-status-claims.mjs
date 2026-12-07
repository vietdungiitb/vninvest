/**
 * audit-status-claims.mjs â€” Phase 6: chá»‘ng tÃ i liá»‡u tá»± thá»‘i.
 *
 * VÃŒ SAO Cáº¦N: ngÃ y 2026-09-27 cáº£ phiÃªn lÃ m viá»‡c káº¿t luáº­n sai ráº±ng 6 slice
 * `tenantreg-*` "chÆ°a cÃ³ code" â€” chá»‰ vÃ¬ Ä‘á»c 1 dÃ²ng stale trong `AGENTS.md` mÃ  khÃ´ng
 * Ä‘á»‘i chiáº¿u `docs/CLAIMS.md` (nÆ¡i cáº£ 6 dÃ²ng Ä‘á»u `released`).
 *
 * Máº·c Ä‘á»‹nh chá»‰ bÃ¡o cÃ¡o; `--strict` (pre-push gá»i) má»›i cháº·n.
 *
 *   node scripts/audit-status-claims.mjs          # bÃ¡o cÃ¡o
 *   node scripts/audit-status-claims.mjs --strict # exit 1 náº¿u target khong doc duoc
 *                                                # hoac con dong thieu verified
 *   node scripts/audit-status-claims.mjs --self-test
 *
 * `--strict` KHONG fail chi vi dang co claim in-progress: agent khac dang lam
 * song song la binh thuong. Claim mo chi duoc BAO CAO, khong chan.
 */
import {
  readFileSync, existsSync, mkdtempSync, mkdirSync, writeFileSync, rmSync,
} from "node:fs";
import { resolve, dirname, join, isAbsolute } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const TARGETS = ["docs/MASTER_TRACKING_2026Q4.md"];
const CLAIMS = "docs/CLAIMS.md";

/**
 * CHá»ˆ soi `## Progress`.
 *
 * LÃ½ do: quy táº¯c ("KhÃ´ng cháº¡y npm install", "Báº¯t buá»™c dÃ¹ng i18n") lÃ  má»‡nh lá»‡nh
 * vÄ©nh viá»…n, khÃ´ng bao giá» thá»‘i â€” Ä‘Ã²i thÃªm má»‘c verified cho chÃºng lÃ  vÃ´ nghÄ©a.
 * Chá»‰ kháº³ng Ä‘á»‹nh TRáº NG THÃI trong `## Progress` má»›i giÃ  theo thá»i gian, vÃ  Ä‘Ã³
 * chÃ­nh lÃ  chá»— Ä‘Ã£ lÃ m tÃ´i káº¿t luáº­n sai ngÃ y 2026-09-27.
 */
const SCOPE_SECTION = /^##\s+Progress\b/;
const SKIP_SECTION = /^##\s+(?!Progress\b)/;

/** DÃ²ng kháº³ng Ä‘á»‹nh tráº¡ng thÃ¡i: cÃ³ "Ä‘Ã£/cÃ²n/chÆ°a/merge/PASS/..." */
const STATUS_RE = /(Ä‘Ã£|chÆ°a|cÃ²n|hoÃ n thÃ nh|merge|released|PASS|FAIL|CHÆ¯A CHáº Y|blocker|tá»“n Ä‘á»ng|sá»‘ng|cháº¿t|cÃ²n sá»‘ng)/i;
/** Má»‘c Ä‘á»ƒ ngÆ°á»i Ä‘á»c biáº¿t kháº³ng Ä‘á»‹nh Ä‘Æ°á»£c kiá»ƒm chá»©ng lÃºc nÃ o. */
const MARKER_RE = /verified\s*:|@ ?[0-9a-f]{7,40}\b|\(20\d\d-\d\d-\d\d\)|Entry \d+|`[0-9a-f]{7,40}`/i;
/** DÃ²ng mang tÃ­nh má»‡nh lá»‡nh, khÃ´ng pháº£i tráº¡ng thÃ¡i. */
const RULE_RE = /^\s*[-*]\s*\*\*(KhÃ´ng|Báº¯t buá»™c|Pháº£i|Quy táº¯c|NguyÃªn táº¯c|CÃ¡ch|HoÃ n nguyÃªn|Cáº¥m)\b/;

const SKIP_RE = /^\s*(#|>|\||```|---)/;
/** Header `###` Ä‘Ã£ cÃ³ marker thÃ¬ marker Ä‘Ã³ phá»§ cáº£ thÃ¢n má»¥c â€” khÃ´ng bÃ¡o láº¡i tá»«ng dÃ²ng. */
const HEADER_RE = /^###\s/;

function auditFile(rel) {
  const f = isAbsolute(rel) ? rel : resolve(REPO, rel);
  if (!existsSync(f)) return null;
  let text;
  try {
    text = readFileSync(f, "utf8");
  } catch {
    return null;
  }
  const lines = text.split("\n");
  const rows = [];
  let inScope = false;
  let sectionVerified = false;
  lines.forEach((line, i) => {
    if (SKIP_SECTION.test(line)) inScope = false;
    if (SCOPE_SECTION.test(line)) inScope = true;
    if (!inScope) return;
    // header moi => reset. Marker o header la du; marker o dong ke tiep cung duoc chap nhan
    // (day la cach quy uoc viet hien tai trong AGENTS.md).
    if (HEADER_RE.test(line)) {
      const nextLine = lines[i + 1] || "";
      sectionVerified = MARKER_RE.test(line) || MARKER_RE.test(nextLine);
    }
    if (sectionVerified) return;
    if (SKIP_RE.test(line)) return;
    if (RULE_RE.test(line)) return;
    if (line.length < 25) return;
    if (!STATUS_RE.test(line)) return;
    if (MARKER_RE.test(line)) return;
    rows.push({ line: i + 1, text: line.trim().slice(0, 110) });
  });
  return rows;
}

/**
 * Claim con MO: quet CA file theo thu tu, dong moi nhat cua moi (agent, branch)
 * thang. Key chi OPEN khi status moi nhat la `in-progress`/`proposed`; mot dong
 * `done`/`released`/`abandoned` o sau DONG claim truoc do (CLAIMS.md append-only).
 * Bo qua agent/branch rong.
 */
function openClaims(rel = CLAIMS) {
  const f = isAbsolute(rel) ? rel : resolve(REPO, rel);
  if (!existsSync(f)) return [];
  let text;
  try {
    text = readFileSync(f, "utf8");
  } catch {
    return [];
  }
  const latest = new Map();
  let cols = null;
  for (const line of text.split("\n")) {
    if (/^#{1,6}\s/.test(line)) { cols = null; continue; }
    if (!line.trim().startsWith("|")) continue;
    const c = line.split("|").map((x) => x.trim());
    const head = c.map((x) => x.toLowerCase());
    const ai = head.indexOf("agent");
    const bi = head.indexOf("branch");
    const si = head.indexOf("status");
    if (ai >= 0 && bi >= 0 && si >= 0) { cols = { ai, bi, si }; continue; }
    if (!cols || /^:?-+:?$/.test(c[cols.ai] || "")) continue;
    const agent = (c[cols.ai] || "").replace(/`/g, "").trim();
    const branch = (c[cols.bi] || "").replace(/`/g, "").split(" -> ")[0].trim();
    const status = (c[cols.si] || "").replace(/`/g, "").toLowerCase();
    if (!agent || !branch) continue;
    latest.set(`${agent}@${branch}`, { agent, branch, status });
  }
  return [...latest.values()]
    .filter((x) => x.status === "in-progress" || x.status === "proposed")
    .map((x) => `${x.agent}@${x.branch} (${x.status})`);
}

function audit(targets = TARGETS, claims = CLAIMS) {
  const out = { total: 0, unreadable: 0, targets: [], open: [] };
  for (const t of targets) {
    const rows = auditFile(t);
    out.targets.push({ target: t, rows });
    if (rows === null) out.unreadable += 1;
    else out.total += rows.length;
  }
  out.open = openClaims(claims);
  return out;
}

const strictExit = (r, strict) => (strict && (r.total > 0 || r.unreadable > 0) ? 1 : 0);

function selfTest() {
  console.log("audit-status-claims SELF-TEST â€” fixture tam, assert strict dung\n");
  const failures = [];
  const check = (name, cond, detail) => {
    if (!cond) failures.push(`${name}: ${detail}`);
  };
  const d = mkdtempSync(join(tmpdir(), "audit-status-"));
  const write = (name, body) => {
    const p = join(d, name);
    mkdirSync(dirname(p), { recursive: true });
    writeFileSync(p, body, "utf8");
    return p;
  };
  const claims = write("CLAIMS.md", [
    "| agent | branch | scope | files | status | since | note |",
    "|---|---|---|---|---|---|---|",
    "| `w-a` | `feat/x -> dev` | viec A | f | proposed | 2026-12-01 | mo |",
    "| `w-a` | `feat/x -> dev` | viec A | f | released | 2026-12-02 | dong |",
    "| `w-b` | `feat/y` | viec B | f | in-progress | 2026-12-03 | mo |",
  ].join("\n") + "\n");
  const marked = write("MARKED.md",
    "## Progress\n\n- ÄÃ£ xong dot 1 (verified: 2026-12-06 @ 4055fcb5c).\n");

  const miss = audit([join(d, "khong-co.md")], claims);
  check("missing target -> strict exit 1", strictExit(miss, true) === 1 && miss.unreadable === 1,
    JSON.stringify(miss));

  const unread = audit([d], claims); // thu muc: exists nhung readFileSync nem loi
  check("unreadable target -> strict exit 1", strictExit(unread, true) === 1 && unread.unreadable === 1,
    JSON.stringify(unread));

  const unmarked = write("UNMARKED.md", "## Progress\n\n- Backend da merge xong toan bo dot nay.\n");
  const u = audit([unmarked], claims);
  check("unmarked status line -> strict exit 1", strictExit(u, true) === 1 && u.total === 1,
    JSON.stringify(u));

  const m = audit([marked], claims);
  check("readable + marked + open claims -> strict exit 0",
    strictExit(m, true) === 0 && m.unreadable === 0 && m.total === 0 && m.open.length === 1,
    JSON.stringify(m));

  check("dedupe: released sau proposed -> dong",
    !m.open.some((x) => x.startsWith("w-a@feat/x")), JSON.stringify(m.open));
  check("dedupe: branch ' -> ' chi lay ben trai",
    m.open.every((x) => !x.includes("->")), JSON.stringify(m.open));

  const claims2 = write("CLAIMS2.md", [
    "| agent | branch | scope | files | status | since | note |",
    "|---|---|---|---|---|---|---|",
    "| `w-c` | `feat/z` | viec C | f | released | 2026-12-01 | dong |",
    "| `w-c` | `feat/z` | viec C | f | proposed | 2026-12-02 | mo lai |",
  ].join("\n") + "\n");
  const m2 = audit([marked], claims2);
  check("dedupe: proposed sau released -> mo lai", m2.open.length === 1, JSON.stringify(m2.open));

  check("TARGETS = MASTER_TRACKING",
    TARGETS.length === 1 && TARGETS[0] === "docs/MASTER_TRACKING_2026Q4.md", JSON.stringify(TARGETS));

  rmSync(d, { recursive: true, force: true });
  if (failures.length) {
    console.error("audit-status-claims --self-test: FAIL");
    for (const f of failures) console.error("  - " + f);
    return 1;
  }
  console.log("audit-status-claims --self-test: PASS (8 case)");
  return 0;
}

function main() {
  if (process.argv.includes("--self-test")) process.exit(selfTest());
  const strict = process.argv.includes("--strict");
  const r = audit();

  console.log("audit-status-claims â€” chá»‘ng tÃ i liá»‡u tá»± thá»‘i\n");
  for (const { target, rows } of r.targets) {
    if (!rows) {
      console.log(`  ${target}: KHÃ”NG Äá»ŒC ÄÆ¯á»¢C`);
      continue;
    }
    console.log(`  ${target}: ${rows.length} dÃ²ng kháº³ng Ä‘á»‹nh tráº¡ng thÃ¡i thiáº¿u má»‘c "verified"`);
    for (const row of rows.slice(0, 8)) console.log(`    L${row.line}: ${row.text}`);
    if (rows.length > 8) console.log(`    â€¦ cÃ²n ${rows.length - 8} dÃ²ng`);
  }

  console.log(`\n  CLAIMS.md Ä‘ang má»Ÿ: ${r.open.length}`);
  for (const o of r.open) console.log(`    ${o}`);

  if (r.unreadable > 0) {
    console.log(`\n  â†’ ${r.unreadable} target KHÃ”NG Äá»ŒC ÄÆ¯á»¢C.`);
  }
  if (r.total === 0 && r.unreadable === 0) {
    console.log("\n  â†’ má»i kháº³ng Ä‘á»‹nh tráº¡ng thÃ¡i Ä‘á»u cÃ³ má»‘c. KHÃ”NG cáº§n thay Ä‘á»•i gÃ¬.");
  } else if (r.total > 0) {
    console.log(`\n  â†’ ${r.total} dÃ²ng nÃªn thÃªm "verified: <YYYY-MM-DD> @ <sha>".`);
  }
  process.exit(strictExit(r, strict));
}

main();

