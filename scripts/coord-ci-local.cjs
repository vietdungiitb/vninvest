#!/usr/bin/env node
/**
 * coord-ci-local.cjs — Generic config-driven local CI fallback runner (zero-quota CI).
 */
"use strict";

const { execFileSync, spawnSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const RC = require("./coord-remote.cjs");

const ROOT = path.resolve(__dirname, "..");

function parseArgs(argv) {
	const out = { fast: false, strict: false, allowBehind: false, skipInstallGates: false, selfTest: false };
	for (const a of argv) {
		if (a === "--fast") out.fast = true;
		else if (a === "--strict") out.strict = true;
		else if (a === "--allow-behind") out.allowBehind = true;
		else if (a === "--skip-install-gates") out.skipInstallGates = true;
		else if (a === "--self-test") out.selfTest = true;
	}
	return out;
}

function loadConfig(root) {
	const cfgPath = path.join(root, ".opencode", "coord.json");
	const defaults = {
		baseBranch: "dev",
		ciLocal: {
			staticGates: [],
			installGates: [
				{ name: "build", npmArgs: ["run", "build"] },
				{ name: "type-check", npmArgs: ["run", "type-check"] },
				{ name: "test", npmArgs: ["test"] },
			],
		},
	};
	if (!fs.existsSync(cfgPath)) return defaults;
	try {
		const raw = JSON.parse(fs.readFileSync(cfgPath, "utf8").replace(/^\uFEFF/, ""));
		return {
			baseBranch: raw.baseBranch || defaults.baseBranch,
			ciLocal: {
				staticGates: Array.isArray(raw.ciLocal?.staticGates) ? raw.ciLocal.staticGates : defaults.ciLocal.staticGates,
				installGates: Array.isArray(raw.ciLocal?.installGates) ? raw.ciLocal.installGates : defaults.ciLocal.installGates,
			},
		};
	} catch {
		return defaults;
	}
}

function buildGatePlan(opts, { baseBranch = "dev", aheadCount = 1, hasNodeModulesBin = true, config } = {}) {
	const cfg = config || { ciLocal: { staticGates: [], installGates: [] } };
	const claimScript = path.join(__dirname, "coord-claim.cjs");
	const regScript = path.join(__dirname, "coord-registry.cjs");
	const guardScript = path.join(__dirname, "coord-guard.cjs");

	const coord = [
		{ name: "coord:check-all-remote", cmd: "node", args: [claimScript, "check", "--all", "--remote"] },
	];
	if (aheadCount > 0) {
		coord.push({
			name: "coord:check-history-remote",
			cmd: "node",
			args: [claimScript, "check", "--history", "--range", `origin/${baseBranch}..HEAD`, "--remote"],
		});
	} else {
		coord.push({ name: "coord:check-history-remote", skipReason: `0 commits ahead of origin/${baseBranch}` });
	}
	coord.push(
		{ name: "coord:registry-self-test", cmd: "node", args: [regScript, "--self-test"] },
		{ name: "coord:claim-self-test", cmd: "node", args: [claimScript, "--self-test"] },
		{ name: "coord:guard-self-test", cmd: "node", args: [guardScript] },
	);

	const statics = (cfg.ciLocal?.staticGates ?? []).map((g) => ({
		name: g.name,
		cmd: g.cmd || "node",
		args: g.args || [],
		advisory: Boolean(g.advisory),
	}));

	const heavy = (cfg.ciLocal?.installGates ?? []).map((g) => {
		if (opts.fast) return { name: g.name, skipReason: "--fast" };
		if (!hasNodeModulesBin) {
			if (opts.skipInstallGates) return { name: g.name, skipReason: "missing node_modules" };
			return { name: g.name, prefailReason: "MISSING_NODE_MODULES: chay npm ci truoc" };
		}
		return { name: g.name, cmd: g.cmd || "npm", args: g.npmArgs || g.args || [] };
	});

	return { coord, statics, heavy };
}

function summarizeResults(results) {
	const failed = results.filter((r) => r.status === "FAIL").length;
	const warned = results.filter((r) => r.status === "WARN").length;
	const skipped = results.filter((r) => r.status === "CHUA-CHAY").length;
	const passed = results.filter((r) => r.status === "PASS").length;
	return { passed, warned, failed, skipped, exitCode: failed > 0 ? 1 : 0 };
}

function classifyGateOutcome(step, exitStatus, opts = {}) {
	if (exitStatus === 0) return { name: step.name, status: "PASS", detail: "exit=0" };
	if (step.advisory && !opts.strict) {
		return { name: step.name, status: "WARN", detail: `exit=${exitStatus ?? 1}, advisory; use --strict to block` };
	}
	return { name: step.name, status: "FAIL", detail: `exit=${exitStatus ?? 1}` };
}

function gitShort(args, cwd) {
	try {
		return execFileSync("git", args, { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).trim();
	} catch { return "(none)"; }
}

function runStep(step, cwd, opts = {}) {
	if (step.skipReason) {
		console.log(`[coord-ci-local] CHUA-CHAY ${step.name} (${step.skipReason})`);
		return { name: step.name, status: "CHUA-CHAY", detail: step.skipReason };
	}
	if (step.prefailReason) {
		console.error(`[coord-ci-local] FAIL ${step.name}: ${step.prefailReason}`);
		return { name: step.name, status: "FAIL", detail: step.prefailReason };
	}
	console.log(`\n[coord-ci-local] === ${step.name} ===`);
	const bin = step.cmd === "node" ? process.execPath : process.platform === "win32" && step.cmd === "npm" ? "npm.cmd" : step.cmd;
	const res = spawnSync(bin, step.args, { cwd, stdio: "inherit", shell: step.cmd !== "node" && process.platform === "win32" });
	const outcome = classifyGateOutcome(step, res.status ?? 1, opts);
	console.log(`[coord-ci-local] ${outcome.status} ${step.name} (${outcome.detail})`);
	return outcome;
}

function syncAndCheckFreshness(opts, cwd, baseBranch) {
	const results = [];
	const baseFetch = spawnSync("git", ["fetch", "--no-tags", "origin", baseBranch], { cwd, encoding: "utf8" });
	results.push(
		baseFetch.status === 0
			? { name: `git:fetch-origin-${baseBranch}`, status: "PASS", detail: "ok" }
			: { name: `git:fetch-origin-${baseBranch}`, status: "FAIL", detail: String(baseFetch.stderr || "").trim() },
	);
	const claimsFetch = RC.fetchRemoteClaims(cwd, { allowOffline: false });
	results.push({
		name: "git:fetch-vnsc-claims",
		status: "PASS",
		detail: claimsFetch.exists ? `${claimsFetch.claims.length} claim(s)` : "not yet initialized",
	});
	const anc = spawnSync("git", ["merge-base", "--is-ancestor", `origin/${baseBranch}`, "HEAD"], { cwd, encoding: "utf8" });
	if (anc.status === 0) {
		results.push({ name: `git:up-to-date-origin-${baseBranch}`, status: "PASS", detail: `HEAD includes origin/${baseBranch}` });
	} else if (opts.allowBehind) {
		results.push({ name: `git:up-to-date-origin-${baseBranch}`, status: "CHUA-CHAY", detail: `behind origin/${baseBranch} (--allow-behind)` });
	} else {
		results.push({ name: `git:up-to-date-origin-${baseBranch}`, status: "FAIL", detail: `HEAD behind origin/${baseBranch}` });
	}
	return results;
}

function runSelfTest() {
	const checks = [];
	const assert = (name, cond) => checks.push({ name, ok: Boolean(cond) });
	const cfg = { ciLocal: { staticGates: [{ name: "s1", args: ["a.js"], advisory: true }], installGates: [{ name: "test", npmArgs: ["test"] }] } };

	const p = parseArgs(["--fast", "--strict", "--allow-behind", "--skip-install-gates"]);
	assert("parseArgs parses all flags", p.fast && p.strict && p.allowBehind && p.skipInstallGates);
	const fastPlan = buildGatePlan(parseArgs(["--fast"]), { baseBranch: "dev", aheadCount: 1, hasNodeModulesBin: false, config: cfg });
	assert("--fast marks installGates as CHUA-CHAY", fastPlan.heavy.every((g) => g.skipReason === "--fast"));
	assert("aheadCount > 0 adds history check", fastPlan.coord.some((g) => g.name === "coord:check-history-remote" && g.cmd === "node"));
	const zeroPlan = buildGatePlan(parseArgs(["--fast"]), { baseBranch: "dev", aheadCount: 0, hasNodeModulesBin: false, config: cfg });
	assert("aheadCount === 0 skips history check", zeroPlan.coord.some((g) => g.name === "coord:check-history-remote" && Boolean(g.skipReason)));
	const strictPlan = buildGatePlan(parseArgs([]), { baseBranch: "dev", aheadCount: 1, hasNodeModulesBin: false, config: cfg });
	assert("missing node_modules fails closed by default", strictPlan.heavy.every((g) => Boolean(g.prefailReason)));
	const warnOut = classifyGateOutcome({ name: "s1", advisory: true }, 1, { strict: false });
	const failOut = classifyGateOutcome({ name: "s1", advisory: true }, 1, { strict: true });
	assert("advisory failure -> WARN default, FAIL with --strict", warnOut.status === "WARN" && failOut.status === "FAIL");
	assert("summarizeResults exits 1 on FAIL and 0 on PASS+WARN+CHUA-CHAY", summarizeResults([{ status: "FAIL" }]).exitCode === 1 && summarizeResults([{ status: "PASS" }, { status: "WARN" }, { status: "CHUA-CHAY" }]).exitCode === 0);

	let bad = 0;
	for (const c of checks) { console.log(`${c.ok ? "PASS" : "FAIL"} ${c.name}`); if (!c.ok) bad++; }
	console.log(`[coord-ci-local] self-test ${bad ? "FAIL" : "PASS"} (${checks.length - bad}/${checks.length})`);
	process.exit(bad ? 1 : 0);
}

function main() {
	const opts = parseArgs(process.argv.slice(2));
	if (opts.selfTest) return runSelfTest();
	const cfg = loadConfig(ROOT);
	const baseBranch = cfg.baseBranch || "dev";
	const results = syncAndCheckFreshness(opts, ROOT, baseBranch);
	const aheadCount = Number.parseInt(gitShort(["rev-list", "--count", `origin/${baseBranch}..HEAD`], ROOT), 10) || 0;
	const hasNodeModulesBin = fs.existsSync(path.join(ROOT, "node_modules", ".bin"));
	const plan = buildGatePlan(opts, { baseBranch, aheadCount, hasNodeModulesBin, config: cfg });
	for (const step of [...plan.coord, ...plan.statics, ...plan.heavy]) {
		results.push(runStep(step, ROOT, opts));
	}
	const summary = summarizeResults(results);
	console.log("\n=== COORD-CI-LOCAL SUMMARY ===");
	console.log(`timestamp=${new Date().toISOString()} commit=${gitShort(["rev-parse", "--short", "HEAD"], ROOT)} origin/${baseBranch}=${gitShort(["rev-parse", "--short", `origin/${baseBranch}`], ROOT)}`);
	for (const r of results) console.log(`  [${r.status}] ${r.name}${r.detail ? ` (${r.detail})` : ""}`);
	console.log(`TOTAL: PASS=${summary.passed} WARN=${summary.warned} FAIL=${summary.failed} CHUA-CHAY=${summary.skipped} -> exit=${summary.exitCode}`);
	process.exit(summary.exitCode);
}

if (require.main === module) main();

module.exports = { parseArgs, loadConfig, buildGatePlan, classifyGateOutcome, summarizeResults };
