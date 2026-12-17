# Rotation Runbook ? DNSE credentials (S5a)

> Scope: H? A (BROKER_SECRET_KEY / SecretStore, versioned) vs H? B (DNSE_CREDENTIAL_FERNET_KEY, Fernet single key for DNSE credential rows). S5a does NOT rotate keys; this documents the safe procedure.

## H? A ? BROKER_SECRET_KEY (SecretStore, versioned) ? HAS overlap
- Env: `BROKER_SECRET_KEY` (current) + retained `BROKER_SECRET_KEY_V<n>` (read-old) + `BROKER_SECRET_VERSION`.
- Overlap is real: old key kept read-only; re-encrypt with `SecretStore.reencrypt()`; then promote/drop old key.
- Refs: `vninvest_core/utils/encryption.py` (versioned keys), `vninvest_core/checks.py` hint.

## H? B ? DNSE_CREDENTIAL_FERNET_KEY (Fernet, single key) ? NO overlap today
Applies to: `identity_access.UserDNSECredential` (api_key_encrypted/api_secret_encrypted) and `identity_access.SystemBrokerCredential` (secrets_cipher).
Current behavior: `_get_fernet()` reads env each call (`identity_access/models.py`), single Fernet key, no previous-key/MultiFernet.

### Preconditions / safety
- Do NOT print/export plaintext secrets to file/git/log. Only masked preview (tail/length) is allowed as evidence.
- Have DB backup/snapshot per ops policy.
- Quiesce (R7): stop api/worker/beat writers (or maintenance window) before backup+re-encrypt to avoid a row being re-written with old key after backup. Confirm no DNSE credential writes in flight.

### Procedure (single-key, no overlap)
1. **Backup ciphertext (no plaintext):** export `secrets_cipher`/`api_key_encrypted`/`api_secret_encrypted` for affected rows + record `masked_preview()` per row. Store backup encrypted/off-repo per ops policy.
2. **Prepare K_new:** generate a new Fernet key (offline). Do NOT commit.
3. **Re-encrypt in-process (one Django shell session on VPS):**
   - Load shell with env K_old active. Read plaintext in memory only (no print).
   - Set `os.environ['DNSE_CREDENTIAL_FERNET_KEY']=K_new` in the same process, then call `set_secrets()/set_credentials()` + `save()` for each row (atomic per row). Plaintext exists only in RAM of this shell session.
   - Do not run concurrent writers (quiesced).
4. **Deploy env change:** set `DNSE_CREDENTIAL_FERNET_KEY=K_new` in deployment env, restart api/worker/beat.
5. **Verify (required):**
   - `masked_preview()` shows same masked tail/length as pre-rotation record (compare tail/length only, never full secret).
   - `resolve_dnse_credentials('realtime')` / `('backfill')` return expected `source_store` and non-empty key pair (confirm by length/tail only).
   - Container logs (first 5 minutes): no `CREDENTIAL_DECRYPT_FAILED`.
   - SOC test-connection for provider dnse = OK.
   - Backfill 1 symbol dry-run / controlled test pair on staging per Ops Guardrails (no duplicate enqueue).
6. **Rollback matrix (R7):**
   - (a) Not re-encrypted yet: restore env K_old + ciphertext backup.
   - (b) Fully re-encrypted to K_new: keep K_new; or re-run procedure with K_old as target (requires quiesce again).
   - (c) Partial re-encrypt (mixed rows): restore FULL ciphertext backup + env K_old; DO NOT restore if any row was newly written after backup (must take fresh backup first). Prefer quiesce to avoid partial state.

## H? B overlap (follow-up, NOT implemented in S5a)
- Target design: add `DNSE_CREDENTIAL_FERNET_KEY_PREVIOUS` and use `MultiFernet([new, previous])` in `_get_fernet()` (pattern like H? A versioned keys), or migrate SystemBrokerCredential to versioned SecretStore.
- Requires its own slice (code + tests + migration/re-encrypt plan). This runbook does NOT claim overlap exists today.
