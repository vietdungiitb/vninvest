"use strict";
// coord-guard.cjs — logic quyet dinh THUAN (F-02: glob + status/stale, khong so chuoi tuyet doi).
// Uy thac hoan toan cho coord-registry.cjs (mot nguon su that). Test: node --test? chay
// truc tiep: node -e "const g=require('./coord-guard.cjs');console.log(g.selfTest())".
// Hinh claim dau vao: { slice, files[], status?, heartbeat?, startedAt?, ttlMinutes?,
//                        denyList?[], denyExemptions?[] }.
const R = require("./coord-registry.cjs");

function toPosix(p) {
	return R.toPosix(p);
}

// Tra { allow, reason }. Claim chet (stale/done) KHONG chan (F-02).
// nowMs truyen vao de test dinh duoc thoi gian.
function decideWrite({ file, mine, others }, nowMs = Date.now()) {
	const f = R.toPosix(file);
	const deny = (mine.denyList ?? []).some((d) => R.norm(d) === R.norm(f));
	if (deny) {
		// Mien deny-list: cho qua NGAY (khong doi hoi nam trong files), nhu checkStaged goc.
		if ((mine.denyExemptions ?? []).includes(f)) return { allow: true, reason: `${f}: deny-list exemption` };
		return { allow: false, reason: `${f}: deny-list, can denyExemptions` };
	}
	const live = R.activeClaims(others ?? [], nowMs).filter((c) => c.slice !== mine.slice);
	const hit = live.find((c) => R.matchesAny(f, c.files ?? []));
	if (hit) return { allow: false, reason: `${f}: dang do claim ${hit.slice} giu` };
	if (!(mine.files ?? []).some((g) => R.matchesGlob(f, g))) {
		return { allow: false, reason: `${f}: ngoai pham vi claim ${mine.slice}` };
	}
	return { allow: true, reason: "ok" };
}

function selfTest() {
	const now = Date.now();
	const iso = new Date(now).toISOString();
	const mk = (slice, files, extra) => ({ slice, files, status: "in-progress", startedAt: iso, heartbeat: iso, ttlMinutes: 60, ...extra });
	const mine = { slice: "A", files: ["src/a/**"], denyList: ["package.json"], denyExemptions: [] };
	const cases = [
		["own glob passes", decideWrite({ file: "src/a/x.ts", mine, others: [] }, now).allow === true],
		["dir glob matches (F-02)", decideWrite({ file: "src/a/deep/y.ts", mine, others: [] }, now).allow === true],
		["other claim blocks", decideWrite({ file: "src/a/x.ts", mine, others: [mk("B", ["src/a/**"])] }, now).allow === false],
		["stale claim khong chan (F-02)", decideWrite({ file: "src/a/x.ts", mine, others: [mk("B", ["src/a/**"], { ttlMinutes: 1 })] }, now + 120000).allow === true],
		["done claim khong chan (F-02)", decideWrite({ file: "src/a/x.ts", mine, others: [mk("B", ["src/a/**"], { status: "done" })] }, now).allow === true],
		["deny-list chan", decideWrite({ file: "package.json", mine, others: [] }, now).allow === false],
		["denyExemptions cho qua", decideWrite({ file: "package.json", mine: { ...mine, denyExemptions: ["package.json"] }, others: [] }, now).allow === true],
		["ngoai pham vi chan", decideWrite({ file: "src/other.ts", mine, others: [] }, now).allow === false],
	];
	const bad = cases.filter(([, ok]) => !ok);
	for (const [name, ok] of cases) console.log(`${ok ? "PASS" : "FAIL"} guard ${name}`);
	if (bad.length) { console.error(`coord-guard self-test FAIL (${bad.length}/${cases.length})`); process.exit(1); }
	console.log(`coord-guard self-test PASS (${cases.length}/${cases.length})`);
}

module.exports = { toPosix, decideWrite, selfTest };
if (require.main === module) selfTest();
