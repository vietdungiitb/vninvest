#!/usr/bin/env node
"use strict";
// coord-claim.cjs — CLI mong tren coord-registry.cjs (reference implementation).
// new: strict mac dinh (CHAN khi trung, --force-overlap de vuot co ly do)
// check --staged/--all | list | count | migrate [--slice] | status
// Registry doc tu .opencode/coord.json? KHONG — vi tri registry co dinh theo
// resolveLiveDir (VNSC_CLAIMS_DIR > git common-dir > docs/claims). Xem CLAIM-SCHEMA.md.
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const R = require("./coord-registry.cjs");
const RC = require("./coord-remote.cjs");

const ROOT = path.resolve(__dirname, "..", "..");
function repoTop(cwd = process.cwd()) {
	try {
		return execFileSync("git", ["rev-parse", "--show-toplevel"], { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
	} catch { return ROOT; }
}
function liveStart() {
	try { return repoTop(); } catch { return ROOT; }
}
function liveDir() {
	return R.resolveLiveDir(liveStart()).dir;
}
function shouldUseRemote(args = {}) {
	return RC.isRemoteEnabled() && !args["no-remote"];
}
function readAll(args = {}) {
	if (args.remote) {
		const cached = RC.readCachedRemoteClaims(liveStart());
		const remote = cached.exists ? cached : RC.fetchRemoteClaims(liveStart(), { allowOffline: false });
		return { claims: remote.claims, errors: remote.errors, dir: RC.getRemoteRef(RC.getRemoteName()), shared: true, via: "remote-only" };
	}
	const local = R.readLiveClaims(liveStart());
	if (!shouldUseRemote(args)) return local;
	const remote = RC.fetchRemoteClaims(liveStart(), { allowOffline: true });
	if (remote.staleRemote && remote.fetchError) {
		console.warn(`[coord] CANH BAO offline (${remote.fetchError}) — dung cache/local`);
	}
	return {
		claims: R.mergeClaimsByFreshness(local.claims, remote.claims),
		errors: [...local.errors, ...remote.errors],
		dir: local.dir,
		shared: local.shared || remote.exists,
		via: remote.staleRemote ? "local+cached-remote" : "local+remote",
	};
}
function fail(title, lines) {
	console.error(`\n[coord] CHAN: ${title}`);
	for (const l of lines ?? []) console.error(`  - ${l}`);
	process.exit(1);
}
function parseArgs(argv) {
	const out = { _: [] };
	const BOOL = new Set(["force-overlap", "skip-overlap-check", "all", "staged", "history", "remote", "no-remote", "force"]);
	for (let i = 0; i < argv.length; i++) {
		const a = argv[i];
		if (a.startsWith("--")) {
			const name = a.slice(2);
			const next = argv[i + 1];
			const hasValue = next !== undefined && !next.startsWith("--");
			if (BOOL.has(name)) out[name] = true;
			else if (name === "worktree") out.worktree = hasValue ? argv[++i] : true;
			else out[name] = hasValue ? argv[++i] : true;
		} else out._.push(a);
	}
	return out;
}
function slugify(s) {
	return String(s).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}
function cmdNew(args) {
	const slice = args.slice ?? args._[0];
	const agent = args.agent ?? process.env.VNSC_AGENT;
	const files = String(args.files ?? "").split(",").map((s) => s.trim()).filter(Boolean);
	if (!slice) fail("thieu --slice", []);
	if (!agent) fail("thieu --agent", []);
	if (!files.length) fail("thieu --files", []);
	const cwdTop = liveStart();
	const branch = args.branch ?? (args.worktree ? `feat/${slugify(slice)}` : currentBranch() || `feat/${slugify(slice)}`);
	const wtPath = args.worktree
		? (args.worktree === true ? path.resolve(cwdTop, "..", "wt", slugify(slice)) : path.resolve(String(args.worktree)))
		: cwdTop;
	const data = {
		slice, agent, branch, worktrees: { repo: wtPath },
		files, denyExemptions: String(args["deny-exemptions"] ?? args.denyExemptions ?? "").split(",").map((s) => s.trim()).filter(Boolean),
		startedAt: nowIso(), heartbeat: nowIso(), ttlMinutes: Number(args.ttl ?? 120), status: "in-progress", note: args.note ?? undefined,
	};
	const forceOverlap = args["force-overlap"] ?? args.forceOverlap;
	const skip = args["skip-overlap-check"] ?? args.skipOverlapCheck;
	const decide = (all) => (skip ? null : R.overlapError(all, slice, files));
	const pre = decide(readAll(args).claims);
	if (pre) {
		if (!forceOverlap) fail("glob moi trung claim active (dung --force-overlap de ghi de co ly do)", pre.split("\n"));
		console.warn(`[coord] CANH BAO (force-overlap):\n${pre}`);
	}
	if (shouldUseRemote(args)) {
		RC.casUpdateRemoteClaim(cwdTop, {
			slice,
			message: `chore(claim): open ${slice} (${agent})`,
			mutateFn: (remoteList) => {
				const rErr = decide(remoteList);
				if (rErr && !forceOverlap) {
					const e = new Error(rErr);
					e.code = "OVERLAP_RACE";
					throw e;
				}
				return data;
			},
		});
	}
	if (args.worktree && !fs.existsSync(wtPath)) {
		const exists = (() => { try { execFileSync("git", ["rev-parse", "--verify", branch], { cwd: cwdTop, stdio: "ignore" }); return true; } catch { return false; } })();
		execFileSync("git", exists ? ["worktree", "add", wtPath, branch] : ["worktree", "add", "-b", branch, wtPath], { cwd: cwdTop, stdio: "inherit" });
	}
	const live = liveDir();
	R.withClaimLock(live, () => {
		const fresh = decide(R.readLiveClaims(cwdTop).claims);
		if (fresh && fresh !== pre) {
			if (!forceOverlap) {
				const e = new Error(fresh);
				e.code = "OVERLAP_RACE";
				throw e;
			}
			console.warn(`[coord] CANH BAO (force-overlap, race):\n${fresh}`);
		}
		R.writeClaimAtomic(live, slice, data);
	});
	console.log(`[coord] tao ${slice} (${files.length} files, branch=${branch})${shouldUseRemote(args) ? ` (+ ${RC.getRemoteName()}/${RC.REMOTE_BRANCH})` : ""}`);
}
function currentBranch() {
	try {
		return execFileSync("git", ["rev-parse", "--abbrev-ref", "HEAD"], { cwd: liveStart(), encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
	} catch { return ""; }
}
function nowIso() {
	return new Date().toISOString();
}
function cmdCheck(args, all) {
	if (args.all) {
		const r = R.checkAll(all);
		if (!r.ok) fail("claim active chong lan", r.errors);
		if (!args.range && !args.staged && !args.files && !args.history) {
			console.log(`[coord] OK: ${r.active.length} claim active, khong chong lan`);
			return;
		}
	}
	if (args.history) {
		if (!args.range) fail("--history can --range <base>..<head>", []);
		const [from, to] = String(args.range).split("..");
		if (!from || !to) fail("--range phai co dang <base>..<head>", [args.range]);
		const commits = historyCommits(from, to);
		const r = R.checkHistory({ claims: all, commits });
		if (!r.ok) fail("history commit nam ngoai claim", r.errors.map((e) => `${e.sha.slice(0, 10)}: ${e.files.join(", ")}`));
		console.log(`[coord-ci] OK: ${commits.length} commit(s) nam trong claims`);
		return;
	}
	let files;
	if (args.range) {
		const spec = String(args.range);
		const [from, to] = spec.split("..");
		if (!from || !to) fail("--range phai co dang <base>..<head>", [spec]);
		files = diffFiles(from, to);
	} else if (args.staged) files = stagedFiles();
	else files = String(args.files ?? "").split(",").map((s) => s.trim()).filter(Boolean);
	if (!files.length) { console.log("[coord] khong co file nao de kiem"); return; }
	const agent = args.agent ?? process.env.VNSC_AGENT;
	const branch = args.branch ?? currentBranch();
	const active = R.activeClaims(all);
	const pool = agent ? active.filter((c) => R.norm(c.agent) === R.norm(agent)) : active.filter((c) => R.norm(c.branch) === R.norm(branch));
	const errs = [];
	for (const f of files) {
		if (R.norm(f).startsWith("docs/claims/")) continue;
		const owners = pool.filter((c) => R.matchesAny(f, c.files));
		if (owners.length !== 1) errs.push(`${f}: ${owners.length === 0 ? "khong thuoc claim nao dang mo" : "trung " + owners.length + " claim"}`);
	}
	if (errs.length) fail(`commit/push ngoai scope (branch=${branch})`, errs);
	console.log(`[coord] OK: ${files.length} file thuoc claim`);
}
function baseRef(cwd = liveStart()) {
	for (const candidate of ["origin/dev", "origin/main"]) {
		try {
			execFileSync("git", ["rev-parse", "--verify", candidate], { cwd, stdio: "ignore" });
			return candidate;
		} catch { /* thu tiep */ }
	}
	return null;
}
function diffFiles(from, to, cwd = liveStart()) {
	try {
		const args = ["log", "--no-merges", "--format=", "--name-only", "--diff-filter=ACMR", `${from}..${to}`];
		const base = baseRef(cwd);
		if (base) args.push("--not", base);
		return [...new Set(execFileSync("git", args, { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).split(/\r?\n/).map((s) => s.trim()).filter(Boolean))];
	} catch { return []; }
}
function historyCommits(from, to, cwd = liveStart()) {
	const log = execFileSync("git", ["log", "--format=%H%x1f%P%x1f%s", "--no-merges", `${from}..${to}`], { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
	const commits = [];
	for (const line of log.split(/\r?\n/).filter(Boolean)) {
		const [sha, , subject] = line.split("\x1f");
		if (!sha) continue;
		const files = execFileSync("git", ["diff-tree", "--no-commit-id", "--name-only", "-r", "--diff-filter=ACMR", sha], { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] })
			.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
		commits.push({ sha, subject, files });
	}
	return commits;
}
function stagedFiles() {
	try {
		return execFileSync("git", ["diff", "--cached", "--name-only", "--diff-filter=ACMR"], { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
	} catch { return []; }
}
function cmdList(all) {
	const now = Date.now();
	console.log("slice | agent | branch | status | files");
	for (const c of all) console.log(`${c.slice} | ${c.agent} | ${c.branch} | ${c.status}${R.isStale(c, now) ? "+STALE" : ""} | ${(c.files ?? []).length}`);
}
function pushRemoteUpdate(slice, data, message, args = {}) {
	if (!shouldUseRemote(args)) return;
	RC.casUpdateRemoteClaim(liveStart(), { slice, message, mutateFn: () => data });
}
function cmdClose(args) {
	const slice = args.slice ?? args._[0];
	if (!slice) fail("thieu --slice", []);
	const live = liveDir();
	const file = path.join(live, `${slice}.json`);
	if (!fs.existsSync(file)) fail(`khong thay claim '${slice}'`, [file]);
	const data = JSON.parse(fs.readFileSync(file, "utf8"));
	data.status = "done";
	data.closedAt = nowIso();
	data.heartbeat = nowIso();
	R.withClaimLock(live, () => R.writeClaimAtomic(live, slice, data));
	pushRemoteUpdate(slice, data, `chore(claim): close ${slice}`, args);
	console.log(`[coord] dong ${slice}`);
}
function cmdHeartbeat(args) {
	const slice = args.slice ?? args._[0];
	if (!slice) fail("thieu --slice", []);
	const live = liveDir();
	const file = path.join(live, `${slice}.json`);
	if (!fs.existsSync(file)) fail(`khong thay claim '${slice}'`, [file]);
	const data = JSON.parse(fs.readFileSync(file, "utf8"));
	data.heartbeat = nowIso();
	R.withClaimLock(live, () => R.writeClaimAtomic(live, slice, data));
	pushRemoteUpdate(slice, data, `chore(claim): heartbeat ${slice}`, args);
	console.log(`[coord] heartbeat ${slice}`);
}
function cmdRequest(args) {
	const slice = args.slice ?? args._[0];
	if (!slice || !args.resource) fail("thieu --slice/--resource", []);
	const resource = R.normalizeResource(args.resource);
	const live = liveDir();
	const file = path.join(live, `${slice}.json`);
	if (!fs.existsSync(file)) fail(`khong thay claim '${slice}'`, [file]);
	const data = JSON.parse(fs.readFileSync(file, "utf8"));
	data.holds = data.holds ?? [];
	data.needs = data.needs ?? [];
	const mins = Number(args.expires ?? 30);
	const expiresAt = new Date(Date.now() + (Number.isFinite(mins) && mins > 0 ? mins : 30) * 60_000).toISOString();
	if (shouldUseRemote(args)) {
		let outcome = "";
		let holderSlice = "";
		let finalData = data;
		RC.casUpdateRemoteClaim(liveStart(), {
			slice,
			message: `chore(claim): request ${resource} (${slice})`,
			mutateFn: (remoteList) => {
				const merged = R.mergeClaimsByFreshness(R.readLiveClaims(liveStart()).claims, remoteList);
				const holder = R.lockHolder(merged, resource, Date.now());
				const next = { ...data, holds: [...data.holds], needs: [...data.needs], heartbeat: nowIso() };
				if (!holder || holder.slice === slice) {
					if (!holder) next.holds.push({ resource, grantedAt: nowIso(), expiresAt });
					outcome = "GRANTED";
				} else {
					holderSlice = holder.slice;
					next.needs.push({ resource, requestedAt: nowIso(), status: "queued" });
					outcome = "QUEUED";
				}
				finalData = next;
				return next;
			},
		});
		R.withClaimLock(live, () => R.writeClaimAtomic(live, slice, finalData));
		console.log(outcome === "GRANTED" ? `[coord] ${slice} GRANTED ${resource}` : `[coord] ${slice} QUEUED ${resource} (holder=${holderSlice})`);
		return;
	}
	const holder = R.lockHolder(R.readLiveClaims(liveStart()).claims, resource, Date.now());
	if (!holder || holder.slice === slice) {
		if (!holder) data.holds.push({ resource, grantedAt: nowIso(), expiresAt });
		R.withClaimLock(live, () => R.writeClaimAtomic(live, slice, data));
		console.log(`[coord] ${slice} GRANTED ${resource}`);
	} else {
		data.needs.push({ resource, requestedAt: nowIso(), status: "queued" });
		R.withClaimLock(live, () => R.writeClaimAtomic(live, slice, data));
		console.log(`[coord] ${slice} QUEUED ${resource} (holder=${holder.slice})`);
	}
}
function cmdRelease(args) {
	const slice = args.slice ?? args._[0];
	if (!slice || !args.resource) fail("thieu --slice/--resource", []);
	const resource = R.normalizeResource(args.resource);
	const live = liveDir();
	const file = path.join(live, `${slice}.json`);
	if (!fs.existsSync(file)) fail(`khong thay claim '${slice}'`, [file]);
	const data = JSON.parse(fs.readFileSync(file, "utf8"));
	data.holds = (data.holds ?? []).filter((h) => h.resource !== resource);
	data.needs = (data.needs ?? []).filter((n) => n.resource !== resource);
	data.heartbeat = nowIso();
	R.withClaimLock(live, () => R.writeClaimAtomic(live, slice, data));
	if (shouldUseRemote(args)) {
		RC.casUpdateRemoteClaim(liveStart(), {
			slice,
			message: `chore(claim): release ${resource} (${slice})`,
			mutateFn: (remoteList) => {
				const now = Date.now();
				const merged = R.mergeClaimsByFreshness(R.mergeClaimsByFreshness(R.readLiveClaims(liveStart()).claims, remoteList), [data]);
				const updates = { [slice]: data };
				const next = R.pickNextGrant(merged, resource, now);
				if (next) {
					const { __file, ...clean } = next.claim;
					clean.needs = (clean.needs ?? []).filter((n) => !(n.resource === resource && n.status === "queued"));
					clean.holds = [...(clean.holds ?? []), { resource, grantedAt: nowIso(), expiresAt: new Date(now + 30 * 60_000).toISOString() }];
					clean.heartbeat = nowIso();
					updates[next.slice] = clean;
				}
				return { __multi: true, updates };
			},
		});
	}
	console.log(`[coord] ${slice} RELEASED ${resource}`);
}
function cmdSync() {
	const state = RC.fetchRemoteClaims(liveStart(), { allowOffline: false });
	const now = Date.now();
	const active = R.activeClaims(state.claims, now);
	console.log(`[coord] sync ${RC.getRemoteName()}/${RC.REMOTE_BRANCH}: exists=${state.exists} total=${state.claims.length} active=${active.length}`);
	for (const c of active) {
		const holds = R.liveHolds(c, now).map((h) => h.resource).join(",");
		console.log(`  - ${c.slice} (${c.agent}, ${c.branch})${holds ? ` holds=[${holds}]` : ""}: ${(c.files ?? []).join(", ")}`);
	}
}
function cmdCount(all) {
	const active = R.activeClaims(all);
	console.log(JSON.stringify({ total: all.length, active: active.length, slices: active.map((c) => c.slice) }));
}
function cmdMigrate(args) {
	let start = ROOT;
	try { start = repoTop(); } catch { /* giu ROOT */ }
	const legacyDir = path.join(start, R.CLAIMS_DIR);
	let common = null;
	try {
		common = execFileSync("git", ["rev-parse", "--git-common-dir"], { cwd: start, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
	} catch { /* khong phai git repo */ }
	if (!common) fail("khong xac dinh duoc git common dir", [start]);
	const target = path.join(path.resolve(start, common), "vnsc", "claims");
	const onlySlice = args.slice ?? args._[0] ?? null;
	const legacy = R.readClaimsDir(legacyDir);
	const cands = R.filterMigrateCandidates(legacy.claims, onlySlice);
	if (cands.length === 0) {
		console.log("[coord] migrate: khong co claim active de copy (khong tao thu muc shared)");
		return;
	}
	let copied = 0, skipped = 0;
	R.withClaimLock(target, () => {
		for (const c of cands) {
			if (fs.existsSync(path.join(target, `${c.slice}.json`)) && !args.force) { skipped++; continue; }
			const { __file, ...data } = c;
			R.writeClaimAtomic(target, c.slice, data);
			copied++;
		}
	});
	console.log(`[coord] migrate: copied=${copied} skipped=${skipped} -> ${target}`);
}
function selfTest() {
	const results = [];
	const expect = (name, cond) => results.push({ name, ok: Boolean(cond) });
	const casRoot = fs.mkdtempSync(path.join(os.tmpdir(), "coord-claim-cas-"));
	const prevRemote = process.env.VNSC_REMOTE_CLAIMS;
	delete process.env.VNSC_REMOTE_CLAIMS;
	try {
		const bare = path.join(casRoot, "bare.git");
		const cloneA = path.join(casRoot, "cloneA");
		const cloneB = path.join(casRoot, "cloneB");
		execFileSync("git", ["init", "--bare", bare], { stdio: "ignore" });
		execFileSync("git", ["clone", bare, cloneA], { stdio: "ignore" });
		execFileSync("git", ["clone", bare, cloneB], { stdio: "ignore" });
		for (const cDir of [cloneA, cloneB]) {
			execFileSync("git", ["-C", cDir, "config", "user.name", "test-agent"], { stdio: "ignore" });
			execFileSync("git", ["-C", cDir, "config", "user.email", "test@example.com"], { stdio: "ignore" });
		}
		execFileSync("git", ["-C", cloneA, "commit", "--allow-empty", "-m", "init"], { stdio: "ignore" });
		execFileSync("git", ["-C", cloneA, "push", "origin", "HEAD:refs/heads/dev"], { stdio: "ignore" });
		execFileSync("git", ["-C", cloneB, "fetch", "origin"], { stdio: "ignore" });

		const now = Date.now();
		const iso = new Date(now).toISOString();
		const mkClaim = (slice, filesList, extra = {}) => ({
			slice, agent: slice.toLowerCase(), branch: `feat/${slice.toLowerCase()}`,
			files: filesList, startedAt: iso, heartbeat: iso, ttlMinutes: 60, status: "in-progress", ...extra,
		});

		const resA = RC.casUpdateRemoteClaim(cloneA, { slice: "SLICE-A", message: "open A", mutateFn: () => mkClaim("SLICE-A", ["src/shared/**"]) });
		expect("1. remote CAS creates vnsc-claims from cloneA", Boolean(resA.commitSha) && resA.claims.length === 1);

		let blockedOverlap = false;
		try {
			RC.casUpdateRemoteClaim(cloneB, {
				slice: "SLICE-B", message: "open B",
				mutateFn: (remoteList) => {
					const err = R.overlapError(remoteList, "SLICE-B", ["src/shared/x.ts"]);
					if (err) { const e = new Error(err); e.code = "OVERLAP_RACE"; throw e; }
					return mkClaim("SLICE-B", ["src/shared/x.ts"]);
				},
			});
		} catch (e) { blockedOverlap = e.code === "OVERLAP_RACE"; }
		expect("2. remote CAS blocks overlapping claim on cloneB", blockedOverlap);

		const resC = RC.casUpdateRemoteClaim(cloneB, {
			slice: "SLICE-C", message: "open C",
			mutateFn: (remoteList) => {
				const err = R.overlapError(remoteList, "SLICE-C", ["src/other/**"]);
				if (err) throw new Error(err);
				return mkClaim("SLICE-C", ["src/other/**"]);
			},
		});
		expect("3. remote CAS allows disjoint claim on cloneB", resC.claims.some((c) => c.slice === "SLICE-A") && resC.claims.some((c) => c.slice === "SLICE-C"));

		RC.casUpdateRemoteClaim(cloneA, {
			slice: "SLICE-A", message: "hold lock",
			mutateFn: () => mkClaim("SLICE-A", ["src/shared/**"], { holds: [{ resource: "staging-deploy", grantedAt: iso, expiresAt: new Date(now + 600_000).toISOString() }] }),
		});
		const bFetched = RC.fetchRemoteClaims(cloneB, { allowOffline: false });
		expect("4. cross-clone lockHolder sees SLICE-A holding staging-deploy", R.lockHolder(bFetched.claims, "staging-deploy", now)?.slice === "SLICE-A");
		expect("5. remote-only checkHistory rejects uncovered file", !R.checkHistory({ claims: bFetched.claims, commits: [{ sha: "d".repeat(40), subject: "bad", files: ["docs/new.md"] }] }).ok);

		let injected = false;
		const resE = RC.casUpdateRemoteClaim(cloneB, {
			slice: "SLICE-E", message: "open E",
			mutateFn: (remoteList) => {
				if (!injected) {
					injected = true;
					RC.casUpdateRemoteClaim(cloneA, { slice: "SLICE-D", message: "open D", mutateFn: () => mkClaim("SLICE-D", ["src/delta/**"]) });
				}
				const err = R.overlapError(remoteList, "SLICE-E", ["src/epsilon/**"]);
				if (err) throw new Error(err);
				return mkClaim("SLICE-E", ["src/epsilon/**"]);
			},
		});
		expect("6. real CAS push conflict retries and merges SLICE-D + SLICE-E", injected && resE.claims.some((c) => c.slice === "SLICE-D") && resE.claims.some((c) => c.slice === "SLICE-E"));

		execFileSync("git", ["-C", cloneB, "checkout", "-b", "feat/x", "origin/dev"], { stdio: "ignore" });
		fs.writeFileSync(path.join(cloneB, "feat1.txt"), "1\n");
		execFileSync("git", ["-C", cloneB, "add", "feat1.txt"], { stdio: "ignore" });
		execFileSync("git", ["-C", cloneB, "commit", "-m", "feat1"], { stdio: "ignore" });
		const oldFeatSha = execFileSync("git", ["-C", cloneB, "rev-parse", "HEAD"], { encoding: "utf8" }).trim();
		execFileSync("git", ["-C", cloneA, "checkout", "-b", "dev-up", "origin/dev"], { stdio: "ignore" });
		fs.writeFileSync(path.join(cloneA, "AGENTS.md"), "# dev\n");
		execFileSync("git", ["-C", cloneA, "add", "AGENTS.md"], { stdio: "ignore" });
		execFileSync("git", ["-C", cloneA, "commit", "-m", "dev up"], { stdio: "ignore" });
		execFileSync("git", ["-C", cloneA, "push", "origin", "dev-up:refs/heads/dev"], { stdio: "ignore" });
		execFileSync("git", ["-C", cloneB, "fetch", "origin", "dev"], { stdio: "ignore" });
		execFileSync("git", ["-C", cloneB, "merge", "origin/dev", "--no-edit"], { stdio: "ignore" });
		fs.mkdirSync(path.join(cloneB, "src"), { recursive: true });
		fs.writeFileSync(path.join(cloneB, "src", "feature.ts"), "export const x = 1;\n");
		execFileSync("git", ["-C", cloneB, "add", "src/feature.ts"], { stdio: "ignore" });
		execFileSync("git", ["-C", cloneB, "commit", "-m", "feat2"], { stdio: "ignore" });
		const newFeatSha = execFileSync("git", ["-C", cloneB, "rev-parse", "HEAD"], { encoding: "utf8" }).trim();
		const ranged = diffFiles(oldFeatSha, newFeatSha, cloneB);
		expect("7. diffFiles excludes origin/dev merge files and keeps branch files", ranged.length === 1 && ranged[0] === "src/feature.ts");
	} finally {
		if (prevRemote === undefined) delete process.env.VNSC_REMOTE_CLAIMS;
		else process.env.VNSC_REMOTE_CLAIMS = prevRemote;
		fs.rmSync(casRoot, { recursive: true, force: true });
	}
	const bad = results.filter((r) => !r.ok);
	for (const r of results) console.log(`${r.ok ? "PASS" : "FAIL"} ${r.name}`);
	if (bad.length) { console.error(`[coord-claim] self-test FAIL (${bad.length}/${results.length})`); process.exit(1); }
	console.log(`[coord-claim] self-test PASS (${results.length}/${results.length})`);
}
function main() {
	const argv = process.argv.slice(2);
	if (argv.includes("--self-test")) return selfTest();
	const cmd = argv[0];
	const args = parseArgs(argv.slice(1));
	if (cmd === "sync") return cmdSync();
	if (cmd === "request") return cmdRequest(args);
	if (cmd === "release") return cmdRelease(args);
	if (cmd === "new") {
		try {
			return cmdNew(args);
		} catch (e) {
			if (e && e.code === "OVERLAP_RACE") fail("glob moi trung claim active (dung --force-overlap de ghi de co ly do)", String(e.message).split("\n"));
			throw e;
		}
	}
	if (cmd === "close") return cmdClose(args);
	if (cmd === "heartbeat") return cmdHeartbeat(args);
	if (cmd === "migrate") return cmdMigrate(args);

	const needsRemote = Boolean(args.all || args.history || args.range || args.remote);
	const { claims: all, errors } = readAll(needsRemote ? args : { ...args, "no-remote": true });
	for (const e of errors) console.error(`[coord] loi du lieu: ${e}`);
	if (cmd === "check") return cmdCheck(args, all);
	if (cmd === "list") return cmdList(all);
	if (cmd === "count" || cmd === "status") return cmdCount(all);
	console.error("usage: node coord-claim.cjs <new|check|list|count|status|sync|request|release|migrate|close|heartbeat|--self-test> [...]");
	process.exit(2);
}
main();
