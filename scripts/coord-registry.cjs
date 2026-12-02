"use strict";
// coord-registry.cjs — registry claim DUNG CHUNG giua cac worktree (reference implementation).
// Port tu scripts/lib/claims.cjs cua vninvestcharts-widget (da kiem chung: 59/59 self-test,
// live cross-worktree CHAN, 3 vong re-audit PASS). Thuan + test duoc, khong phu thuoc OpenCode.
//
// Quyet dinh thiet ke (tra loi truc tiep review F-01..F-03):
// - Moi claim 1 file JSON (ten = slice). Ghi atomic (tmp + rename), lock doc-quyen O_EXCL.
// - Overlap = glob (khong phai so chuoi tuyet doi) + chi xet claim ACTIVE (in-progress,
//   con han TTL). Claim chet (stale/done) khong chan ai.
// - Vi tri live: VNSC_CLAIMS_DIR (test) > git common-dir/.git/vnsc/claims (da migrate)
//   > legacy docs/claims. Common-dir xu ly duoc ca truong hop .git LA FILE (linked worktree).
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");

const CLAIMS_DIR = "docs/claims";
const SHARED_SUBDIR = path.join("vnsc", "claims");
const LIVE_DIR_ENV = "VNSC_CLAIMS_DIR";
const REQUIRED = ["slice", "agent", "branch", "files", "status", "startedAt", "ttlMinutes"];

function toPosix(p) {
	return String(p).replace(/\\/g, "/").replace(/^\.\//, "");
}
function norm(p) {
	const s = toPosix(p).replace(/\/+$/, "");
	return process.platform === "win32" ? s.toLowerCase() : s;
}
function hasWildcard(g) {
	return /[*?]/.test(g);
}
function globToRegExp(glob) {
	const g = toPosix(glob);
	let re = "";
	for (let i = 0; i < g.length; i++) {
		const c = g[i];
		if (c === "*") {
			if (g[i + 1] === "*") {
				i++;
				if (g[i + 1] === "/") { i++; re += "(?:.*/)?"; } else { re += ".*"; }
			} else { re += "[^/]*"; }
		} else if (c === "?") { re += "[^/]"; }
		else if ("\\^$+.()|{}[]".includes(c)) { re += "\\" + c; }
		else { re += c; }
	}
	return new RegExp(`^${re}$`, process.platform === "win32" ? "i" : "");
}
function matchesGlob(file, glob) {
	const f = norm(file);
	const g = norm(glob);
	if (g.endsWith("/**")) {
		const base = g.slice(0, -3);
		return f === base || f.startsWith(`${base}/`);
	}
	return globToRegExp(g).test(f);
}
function matchesAny(file, globs) {
	return (globs ?? []).some((g) => matchesGlob(file, g));
}
function isStale(claim, now) {
	const last = Date.parse(claim.heartbeat ?? claim.startedAt ?? "");
	if (Number.isNaN(last)) return true;
	const ttl = Number(claim.ttlMinutes ?? 0);
	if (!Number.isFinite(ttl) || ttl <= 0) return true;
	return now - last > ttl * 60_000;
}
function activeClaims(all, now = Date.now()) {
	return (all ?? []).filter((c) => c.status === "in-progress" && !isStale(c, now));
}
function staticPrefix(glob) {
	const g = norm(glob);
	const i = g.search(/[*?]/);
	if (i === -1) return g;
	const head = g.slice(0, i);
	const cut = head.lastIndexOf("/");
	return cut === -1 ? "" : head.slice(0, cut);
}
function prefixOverlap(a, b) {
	if (!a || !b) return true;
	return a === b || a.startsWith(`${b}/`) || b.startsWith(`${a}/`);
}
function globOverlap(ga, gb) {
	const a = norm(ga);
	const b = norm(gb);
	if (!hasWildcard(a) && !hasWildcard(b)) return a === b;
	if (!hasWildcard(a)) return matchesGlob(a, b);
	if (!hasWildcard(b)) return matchesGlob(b, a);
	return prefixOverlap(staticPrefix(a), staticPrefix(b));
}
function claimOverlap(claimA, claimB) {
	for (const fa of claimA.files ?? []) {
		for (const fb of claimB.files ?? []) {
			if (globOverlap(fa, fb)) return { a: fa, b: fb };
		}
	}
	return null;
}
function readClaimsDir(dir, label = CLAIMS_DIR) {
	const claims = [];
	const errors = [];
	if (!fs.existsSync(dir)) return { claims, errors, dir };
	for (const name of fs.readdirSync(dir).sort()) {
		if (!name.endsWith(".json")) continue;
		let data;
		try {
			data = JSON.parse(fs.readFileSync(path.join(dir, name), "utf8").replace(/^\uFEFF/, ""));
		} catch (e) {
			errors.push(`${label}/${name}: JSON hong (${e.message})`);
			continue;
		}
		for (const k of REQUIRED) {
			if (data[k] === undefined || data[k] === null || data[k] === "") errors.push(`${label}/${name}: thieu '${k}'`);
		}
		if (!Array.isArray(data.files) || data.files.length === 0) errors.push(`${label}/${name}: 'files' rong`);
		claims.push({ ...data, __file: `${label}/${name}` });
	}
	return { claims, errors, dir };
}
// F-03: resolve qua git common-dir; .git LA FILE (linked worktree) van dung vi
// rev-parse tra duong dan tuyet doi, path.resolve bo qua startDir khi da tuyet doi.
function resolveLiveDir(startDir) {
	const override = String(process.env[LIVE_DIR_ENV] ?? "").trim();
	if (override) return { dir: path.resolve(override), shared: true, via: "env" };
	try {
		const common = execFileSync("git", ["rev-parse", "--git-common-dir"], {
			cwd: startDir, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"],
		}).trim();
		if (common) {
			const dir = path.join(path.resolve(startDir, common), SHARED_SUBDIR);
			if (fs.existsSync(dir)) return { dir, shared: true, via: "common-dir" };
		}
	} catch { /* khong phai git repo => legacy */ }
	return { dir: path.join(path.resolve(startDir), CLAIMS_DIR), shared: false, via: "legacy" };
}
function mergeClaimLists(legacyClaims, liveClaims) {
	const map = new Map();
	for (const c of legacyClaims ?? []) map.set(c.slice, c);
	for (const c of liveClaims ?? []) map.set(c.slice, c); // live thang
	return [...map.values()];
}
function claimTimestamp(c) {
	const t = Date.parse(c?.heartbeat ?? c?.closedAt ?? c?.startedAt ?? "");
	return Number.isNaN(t) ? 0 : t;
}
function mergeClaimsByFreshness(baseClaims, incomingClaims) {
	const map = new Map();
	for (const c of baseClaims ?? []) map.set(c.slice, c);
	for (const inc of incomingClaims ?? []) {
		const cur = map.get(inc.slice);
		if (!cur) { map.set(inc.slice, inc); continue; }
		const tInc = claimTimestamp(inc);
		const tCur = claimTimestamp(cur);
		if (tInc > tCur) map.set(inc.slice, inc);
		else if (tInc === tCur && !(cur.status === "done" && inc.status !== "done")) map.set(inc.slice, inc);
	}
	return [...map.values()];
}
const RESOURCE_RE = /^[a-z0-9][a-z0-9:_\-./]{0,79}$/i;
function normalizeResource(raw) {
	const s = String(raw ?? "").trim().toLowerCase();
	if (!RESOURCE_RE.test(s)) throw new Error(`resource khong hop le: '${raw}'`);
	return s;
}
function liveHolds(claim, now = Date.now()) {
	return (claim?.holds ?? []).filter((h) => Date.parse(h.expiresAt) > now);
}
function lockHolder(all, resource, now = Date.now()) {
	const r = String(resource).toLowerCase();
	for (const c of activeClaims(all, now)) {
		if (liveHolds(c, now).some((h) => String(h.resource).toLowerCase() === r)) return c;
	}
	return null;
}
function lockQueue(all, resource) {
	const r = String(resource).toLowerCase();
	const q = [];
	for (const c of all ?? []) {
		if (c.status !== "in-progress") continue;
		for (const n of c.needs ?? []) {
			if (String(n.resource).toLowerCase() === r && n.status === "queued") q.push({ slice: c.slice, requestedAt: n.requestedAt });
		}
	}
	return q.sort((a, b) => Date.parse(a.requestedAt) - Date.parse(b.requestedAt));
}
function pickNextGrant(all, resource, now = Date.now()) {
	const r = String(resource).toLowerCase();
	if (lockHolder(all, r, now)) return null;
	const q = lockQueue(all, r);
	if (q.length === 0) return null;
	const claim = (all ?? []).find((c) => c.slice === q[0].slice) ?? null;
	return claim ? { slice: q[0].slice, claim } : null;
}
function readLiveClaims(startDir) {
	const { dir, shared, via } = resolveLiveDir(startDir);
	if (!shared) {
		const out = readClaimsDir(dir, CLAIMS_DIR);
		return { ...out, dir, shared, via };
	}
	const legacy = readClaimsDir(path.join(path.resolve(startDir), CLAIMS_DIR), CLAIMS_DIR);
	const live = readClaimsDir(dir, ".git/vnsc/claims");
	return { claims: mergeClaimLists(legacy.claims, live.claims), errors: [...legacy.errors, ...live.errors], dir, shared, via };
}
function writeClaimAtomic(dir, name, data) {
	fs.mkdirSync(dir, { recursive: true });
	const dest = path.join(dir, `${name}.json`);
	const tmpFile = path.join(dir, `.${name}.${process.pid}.tmp`);
	fs.writeFileSync(tmpFile, `${JSON.stringify(data, null, 2)}\n`, "utf8");
	fs.renameSync(tmpFile, dest);
	return dest;
}
function withClaimLock(dir, fn, timeoutMs = 10000) {
	fs.mkdirSync(dir, { recursive: true });
	const lock = path.join(dir, ".lock");
	const start = Date.now();
	let fd = null;
	while (fd === null) {
		try {
			fd = fs.openSync(lock, "wx");
		} catch (e) {
			if (e.code !== "EEXIST") throw e;
			if (Date.now() - start > timeoutMs) throw new Error(`claim lock timeout: ${dir}`);
			try {
				if (Date.now() - fs.statSync(lock).mtimeMs > 30000) fs.rmSync(lock, { force: true });
			} catch { /* lock vua bien mat */ }
			Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 50);
		}
	}
	try {
		return fn();
	} finally {
		try { fs.closeSync(fd); } catch { /* bo qua */ }
		try { fs.rmSync(lock, { force: true }); } catch { /* bo qua */ }
	}
}
// F-02: chi ACTIVE chan (stale/done/own-slice bo qua). Tra string ly do hoac null.
function findLiveOverlaps(allClaims, slice, files, now = Date.now()) {
	const hits = [];
	for (const c of activeClaims(allClaims ?? [], now)) {
		if (c.slice === slice) continue;
		for (const mine of files ?? []) {
			const ov = claimOverlap({ files: [mine] }, c);
			if (ov) { hits.push({ slice: c.slice, agent: c.agent, mine: ov.a, theirs: ov.b }); break; }
		}
	}
	return hits;
}
function checkAll(allClaims, now = Date.now()) {
	const errors = [];
	const active = activeClaims(allClaims ?? [], now);
	for (let i = 0; i < active.length; i++) {
		for (let j = i + 1; j < active.length; j++) {
			const ov = claimOverlap(active[i], active[j]);
			if (ov) errors.push(`chong lan: '${active[i].slice}' (${ov.a}) <-> '${active[j].slice}' (${ov.b})`);
		}
	}
	return { ok: errors.length === 0, errors, active };
}
function overlapError(allClaims, slice, files, now = Date.now()) {
	const hits = findLiveOverlaps(allClaims, slice, files, now);
	return hits.length === 0 ? null : `glob moi trung claim active:\n${hits.map((h) => `  - ${h.slice} (${h.agent}): ${h.mine} >< ${h.theirs}`).join("\n")}`;
}
function checkHistory({ claims, commits }) {
	const errors = [];
	for (const commit of commits ?? []) {
		if (!commit || !Array.isArray(commit.files)) continue;
		const relevant = commit.files.map((f) => toPosix(f)).filter((f) => f && !f.startsWith(`${CLAIMS_DIR}/`));
		if (relevant.length === 0) continue;
		const failing = relevant.filter((f) => !(claims ?? []).some((c) => matchesAny(f, c.files)));
		if (failing.length > 0) errors.push({ sha: commit.sha, subject: commit.subject, files: failing });
	}
	return { ok: errors.length === 0, errors };
}
function filterMigrateCandidates(legacyClaims, onlySlice, now = Date.now()) {
	return (legacyClaims ?? []).filter(
		(c) => c.status === "in-progress" && !isStale(c, now) && (!onlySlice || c.slice === onlySlice),
	);
}
function selfTest() {
	const os = require("node:os");
	const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "coord-registry-"));
	const results = [];
	const expect = (name, cond) => results.push({ name, ok: Boolean(cond) });
	const now = Date.now();
	const iso = new Date(now).toISOString();
	const live = (extra) => ({ slice: "S", agent: "a", branch: "feat/s", files: ["src/widget/Foo.ts"], status: "in-progress", startedAt: iso, heartbeat: iso, ttlMinutes: 60, ...extra });

	expect("glob ** khop file con", matchesGlob("src/widget/Foo.ts", "src/**"));
	expect("glob ** giua pattern khop sau", matchesGlob("src/a/b/x.ts", "src/**/x.ts"));
	expect("glob ** giua pattern khong khop sai ten", !matchesGlob("src/a/b/y.ts", "src/**/x.ts"));
	expect("exact khop", matchesGlob("src/a.ts", "src/a.ts"));
	expect("exact khac ten khong khop", !matchesGlob("src/b.ts", "src/a.ts"));
	expect("stale bi loai", activeClaims([live({ ttlMinutes: 1 })], now + 120000).length === 0);
	expect("done bi loai", activeClaims([live({ status: "done" })], now).length === 0);
	expect("overlap tim thay", findLiveOverlaps([live()], "NEW", ["src/widget/Foo.ts"], now).length === 1);
	expect("own-slice bo qua", findLiveOverlaps([live()], "S", ["src/widget/Foo.ts"], now).length === 0);
	expect("stale khong chan", findLiveOverlaps([live({ ttlMinutes: 1 })], "NEW", ["src/widget/Foo.ts"], now + 120000).length === 0);
	expect("merge live thang", mergeClaimLists([{ slice: "M", v: 1 }], [{ slice: "M", v: 2 }])[0].v === 2);
	expect("checkAll bat overlap", checkAll([live({ slice: "P" }), live({ slice: "Q" })], now).ok === false);
	expect("checkAll disjoint pass", checkAll([live({ slice: "P", files: ["src/p/**"] }), live({ slice: "Q", files: ["src/q/**"] })], now).ok === true);

	// Cross-root: hai root khac nhau + chung 1 dir => thay nhau (Proof C).
	const shared = fs.mkdtempSync(path.join(os.tmpdir(), "coord-shared-"));
	const prev = process.env[LIVE_DIR_ENV];
	process.env[LIVE_DIR_ENV] = shared;
	try {
		writeClaimAtomic(shared, "XA", live({ slice: "XA" }));
		const seen = readLiveClaims(path.join(tmp, "root-khong-ton-tai")).claims.some((c) => c.slice === "XA");
		expect("cross-root visible", seen === true);
		try {
			fs.writeFileSync(path.join(shared, ".lock"), "held\n", "utf8");
			withClaimLock(shared, () => "never", 200);
			expect("lock timeout khi bi giu", false);
		} catch { expect("lock timeout khi bi giu", true); }
		try { fs.rmSync(path.join(shared, ".lock"), { force: true }); } catch { /* bo qua */ }
		try {
			withClaimLock(shared, () => { const e = new Error("boom"); e.code = "X"; throw e; });
		} catch { /* nuot nhu catch ngoai cua CLI */ }
		expect("lock nha khi fn throw", !fs.existsSync(path.join(shared, ".lock")));
	} finally {
		if (prev === undefined) delete process.env[LIVE_DIR_ENV];
		else process.env[LIVE_DIR_ENV] = prev;
		fs.rmSync(shared, { recursive: true, force: true });
	}
	fs.rmSync(tmp, { recursive: true, force: true });

	// Freshness merge, resource lock & checkHistory tests (Tầng 1.5)
	const older = { slice: "F1", agent: "a", branch: "feat/f1", files: ["src/**"], status: "in-progress", startedAt: iso, heartbeat: iso, ttlMinutes: 60 };
	const newer = { ...older, status: "done", heartbeat: new Date(now + 10_000).toISOString() };
	const mf = mergeClaimsByFreshness([older], [newer]);
	expect("mergeClaimsByFreshness prefers newer heartbeat", mf.length === 1 && mf[0].status === "done");
	const mfTie = mergeClaimsByFreshness([{ ...older, status: "done" }], [older]);
	expect("mergeClaimsByFreshness done beats in-progress on tie", mfTie[0].status === "done");

	const holder = live({ slice: "LA", holds: [{ resource: "staging-deploy", grantedAt: iso, expiresAt: new Date(now + 60_000).toISOString() }] });
	const waiter = live({ slice: "LB", needs: [{ resource: "staging-deploy", requestedAt: iso, status: "queued" }] });
	expect("lockHolder finds active holder", lockHolder([holder, waiter], "staging-deploy", now)?.slice === "LA");
	expect("pickNextGrant returns null while held", pickNextGrant([holder, waiter], "staging-deploy", now) === null);
	expect("pickNextGrant grants head when free", pickNextGrant([waiter], "staging-deploy", now)?.slice === "LB");

	expect("checkHistory accepts covered file", checkHistory({ claims: [older], commits: [{ sha: "a".repeat(40), subject: "ok", files: ["src/x.ts"] }] }).ok);
	expect("checkHistory rejects uncovered file", !checkHistory({ claims: [older], commits: [{ sha: "b".repeat(40), subject: "bad", files: ["docs/x.md"] }] }).ok);

	const bad = results.filter((r) => !r.ok);
	for (const r of results) console.log(`${r.ok ? "PASS" : "FAIL"} ${r.name}`);
	if (bad.length) { console.error(`coord-registry self-test FAIL (${bad.length}/${results.length})`); process.exit(1); }
	console.log(`coord-registry self-test PASS (${results.length}/${results.length})`);
}

module.exports = {
	CLAIMS_DIR, REQUIRED, toPosix, norm, matchesGlob, matchesAny, isStale, activeClaims,
	globOverlap, claimOverlap, readClaimsDir, resolveLiveDir, mergeClaimLists, mergeClaimsByFreshness,
	normalizeResource, liveHolds, lockHolder, lockQueue, pickNextGrant,
	readLiveClaims, writeClaimAtomic, withClaimLock, findLiveOverlaps, overlapError, checkAll, checkHistory, filterMigrateCandidates,
};

if (require.main === module && process.argv.includes("--self-test")) selfTest();
