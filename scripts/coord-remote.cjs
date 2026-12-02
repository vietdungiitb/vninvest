"use strict";
/**
 * coord-remote.cjs — Distributed CAS claim & resource-lock registry on orphan branch `vnsc-claims`.
 */
const { execFileSync } = require("node:child_process");
const R = require("./coord-registry.cjs");

const REMOTE_BRANCH = process.env.VNSC_CLAIMS_BRANCH || "vnsc-claims";

function getRemoteName(override) {
	return override || process.env.VNSC_CLAIMS_REMOTE || "origin";
}

function getRemoteRef(remote, branch = REMOTE_BRANCH) {
	return `refs/remotes/${remote}/${branch}`;
}

function isRemoteEnabled() {
	if (process.env.VNSC_REMOTE_CLAIMS === "0") return false;
	if (process.env.VNSC_OFFLINE_CLAIMS === "1") return false;
	return true;
}

const REQUIRED_FIELDS = R.REQUIRED ?? [
	"slice",
	"agent",
	"branch",
	"files",
	"status",
	"startedAt",
	"ttlMinutes",
];

function gitExec(args, cwd, { input, env } = {}) {
	return execFileSync("git", args, {
		cwd,
		input,
		encoding: "utf8",
		env: env ? { ...process.env, ...env } : process.env,
		stdio: [input !== undefined ? "pipe" : "ignore", "pipe", "pipe"],
	}).trim();
}

function tryGit(args, cwd, opts) {
	try {
		return { ok: true, out: gitExec(args, cwd, opts), err: "" };
	} catch (e) {
		return {
			ok: false,
			out: String(e.stdout ?? "").trim(),
			err: String(e.stderr ?? e.message ?? "").trim(),
		};
	}
}

function parseTreeEntries(treeText) {
	const entries = new Map();
	for (const line of String(treeText || "").split(/\r?\n/)) {
		if (!line.trim()) continue;
		const tabIdx = line.indexOf("\t");
		if (tabIdx === -1) continue;
		const meta = line.slice(0, tabIdx).trim().split(/\s+/);
		const name = line.slice(tabIdx + 1).trim();
		if (meta[1] === "blob" && meta[2] && name) {
			entries.set(name, meta[2]);
		}
	}
	return entries;
}

function validateClaimData(data, label) {
	const errors = [];
	for (const k of REQUIRED_FIELDS) {
		if (data[k] === undefined || data[k] === null || data[k] === "") {
			errors.push(`${label}: thieu truong '${k}'`);
		}
	}
	if (!Array.isArray(data.files) || data.files.length === 0) {
		errors.push(`${label}: 'files' phai la mang khong rong`);
	}
	return errors;
}

function readCachedRemoteClaims(cwd, opts = {}) {
	const remote = getRemoteName(opts.remote);
	const branch = opts.branch || REMOTE_BRANCH;
	const ref = getRemoteRef(remote, branch);
	const rev = tryGit(["rev-parse", "--verify", ref], cwd);
	if (!rev.ok || !rev.out) {
		return { ok: true, exists: false, parentSha: null, entries: new Map(), claims: [], errors: [] };
	}
	const parentSha = rev.out;
	const entries = parseTreeEntries(gitExec(["ls-tree", parentSha], cwd));
	const list = [];
	const errors = [];
	const remoteLabel = `${remote}/${branch}`;

	for (const name of [...entries.keys()].sort()) {
		if (!name.endsWith(".json")) continue;
		const label = `${remoteLabel}/${name}`;
		let data;
		try {
			data = JSON.parse(gitExec(["cat-file", "-p", entries.get(name)], cwd).replace(/^\uFEFF/, ""));
		} catch (e) {
			errors.push(`${label}: JSON hong (${e.message})`);
			continue;
		}
		errors.push(...validateClaimData(data, label));
		list.push({ ...data, __file: label });
	}
	return { ok: true, exists: true, parentSha, entries, claims: list, errors };
}

function isMissingRemoteRefError(stderr) {
	return /couldn't find remote ref|no matching refs/i.test(String(stderr || ""));
}

function isCasConflictError(stderr) {
	return /non-fast-forward|fetch first|stale info|cannot lock ref|\[rejected\]/i.test(String(stderr || ""));
}

function fetchRemoteClaims(cwd, opts = {}) {
	const remote = getRemoteName(opts.remote);
	const branch = opts.branch || REMOTE_BRANCH;
	const refSpec = `refs/heads/${branch}:${getRemoteRef(remote, branch)}`;
	const res = tryGit(["fetch", "--no-tags", remote, refSpec], cwd);
	if (res.ok) return readCachedRemoteClaims(cwd, { remote, branch });
	if (isMissingRemoteRefError(res.err)) {
		return { ok: true, exists: false, parentSha: null, entries: new Map(), claims: [], errors: [] };
	}
	if (opts.allowOffline) {
		const cached = readCachedRemoteClaims(cwd, { remote, branch });
		return { ...cached, staleRemote: true, fetchError: res.err };
	}
	throw new Error(
		`khong fetch duoc ${remote}/${branch}: ${res.err}. Kiem tra mang/auth hoac dat VNSC_OFFLINE_CLAIMS=1 neu dang offline.`,
	);
}

function commitEnv(cwd) {
	const hasName = tryGit(["config", "--get", "user.name"], cwd).ok;
	const hasEmail = tryGit(["config", "--get", "user.email"], cwd).ok;
	const env = {};
	if (!hasName && !process.env.GIT_AUTHOR_NAME) env.GIT_AUTHOR_NAME = "vnsc-claims";
	if (!hasEmail && !process.env.GIT_AUTHOR_EMAIL) env.GIT_AUTHOR_EMAIL = "claims@vninvestcharts.local";
	if (!hasName && !process.env.GIT_COMMITTER_NAME) env.GIT_COMMITTER_NAME = "vnsc-claims";
	if (!hasEmail && !process.env.GIT_COMMITTER_EMAIL) env.GIT_COMMITTER_EMAIL = "claims@vninvestcharts.local";
	return env;
}

function casUpdateRemoteClaim(cwd, { slice, mutateFn, message, remote, branch = REMOTE_BRANCH, maxRetries = 4 }) {
	const targetRemote = getRemoteName(remote);
	const env = commitEnv(cwd);

	for (let attempt = 0; attempt < maxRetries; attempt++) {
		const state = fetchRemoteClaims(cwd, { remote: targetRemote, branch, allowOffline: false });
		const result = mutateFn(state.claims, state);
		if (!result) throw new Error(`mutateFn khong tra du lieu cho '${slice}'`);

		const updates = result.__multi && result.updates ? result.updates : { [slice]: result };
		const nextEntries = new Map(state.entries);
		for (const [sName, sData] of Object.entries(updates)) {
			const blobSha = gitExec(["hash-object", "-w", "--stdin"], cwd, {
				input: `${JSON.stringify(sData, null, 2)}\n`,
			});
			nextEntries.set(`${sName}.json`, blobSha);
		}

		const treeLines = [...nextEntries.keys()]
			.sort()
			.map((name) => `100644 blob ${nextEntries.get(name)}\t${name}`);
		const treeSha = gitExec(["mktree"], cwd, { input: `${treeLines.join("\n")}\n` });

		const commitArgs = ["commit-tree", treeSha];
		if (state.parentSha) commitArgs.push("-p", state.parentSha);
		commitArgs.push("-m", message || `chore(claim): update ${slice}`);
		const commitSha = gitExec(commitArgs, cwd, { env });

		const pushRes = tryGit(["push", "--no-verify", targetRemote, `${commitSha}:refs/heads/${branch}`], cwd);
		if (pushRes.ok) {
			tryGit(["update-ref", getRemoteRef(targetRemote, branch), commitSha], cwd);
			const refreshed = readCachedRemoteClaims(cwd, { remote: targetRemote, branch });
			return { commitSha, data: result, claims: refreshed.claims };
		}
		if (isCasConflictError(pushRes.err) && attempt < maxRetries - 1) continue;
		throw new Error(`git push ${targetRemote}/${branch} that bai: ${pushRes.err}`);
	}
	throw new Error(`CAS conflict after ${maxRetries} retries on ${targetRemote}/${branch}`);
}

function syncLocalFromRemote(cwd, remoteClaims) {
	const local = R.readLiveClaims(cwd);
	return { ...local, claims: R.mergeClaimsByFreshness(local.claims, remoteClaims ?? []) };
}

module.exports = {
	REMOTE_BRANCH,
	getRemoteName,
	getRemoteRef,
	isRemoteEnabled,
	readCachedRemoteClaims,
	fetchRemoteClaims,
	casUpdateRemoteClaim,
	syncLocalFromRemote,
};
