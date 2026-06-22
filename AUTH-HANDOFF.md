# AUTH-HANDOFF — ProofPass

This is the only step in the whole project that requires you, personally,
to act. Claude cannot complete it — `anna-app login` opens an interactive
device-flow browser authorization that has to run on a machine with a
browser and your Anna account.

## 1. Exact login command

```bash
anna-app login --host https://anna.partners
```

If your account lives on a different Anna host (e.g. a self-hosted or
team nexus), use that URL instead. `https://anna.partners` is the public
Anna developer host referenced throughout this project's documentation
research (`anna.partners/developers`).

If you're on a machine without a browser available to the CLI (e.g. SSH
session), add `--no-browser` and the CLI will print a URL + code to open
manually on another device:

```bash
anna-app login --host https://anna.partners --no-browser
```

## 2. Where you get the host / account / PAT information

- **Host**: `https://anna.partners` (the public developer hub) unless you
  were given a different nexus URL by whoever issued your account.
- **Account**: your existing Anna account — the device-flow login will
  ask you to approve the CLI's access from inside your normal Anna
  session in the browser. You do not need to look up or copy a PAT
  yourself; the CLI mints it automatically after you approve, and saves
  it to `~/.config/anna/credentials.json` on this machine.
- If you don't yet have an Anna account, you'd need to create one at
  `https://anna.partners` first, then run the login command above.
- You will also need a **developer handle** before publishing your first
  app (a one-time step, separate from login — see step 3).

## 3. Commands you must run manually

Run these yourself, in order, on the machine where you want the
authenticated session to live:

```bash
# Step 1 — log in (opens a browser, you approve)
anna-app login --host https://anna.partners

# Step 2 — confirm it worked
anna-app whoami

# Step 3 — set a developer handle, ONLY if whoami shows you don't have
# one yet (required before your first app publish; one-time, permanent
# per the CLI's own description — "Set or rename your developer handle")
anna-app account set-handle <your-chosen-handle>
```

Pick `<your-chosen-handle>` carefully — it becomes part of your public
`@handle/slug` namespace for every app you publish.

## 4. Commands Claude should run immediately after your login

Once you confirm `anna-app whoami` shows an authenticated account, tell
Claude to proceed, and Claude will run:

```bash
bash scripts/post-login-release.sh
```

(See that script for the full automated sequence: APS storage check, one
real AI rewrite attempt, Executa mint, ID propagation, validation,
regression, final boot, and App publish — each gated on the previous
step succeeding.)

You can also ask Claude to run it in dry-run mode first:

```bash
bash scripts/post-login-release.sh --dry-run
```

## 5. Expected success indicators

- `anna-app whoami` prints your account handle/host instead of
  `(no accounts — run anna-app login --host <nexus-url>)`.
- `anna-app executa publish --dry-run --json` (run by the release
  script) no longer prints `no PAT on disk`.
- The release script's final output ends with a clear `RELEASE: PASS`
  or `RELEASE: BLOCKED` line — never silently exits.

## 6. Safe failure recovery

- If login fails or is cancelled partway, nothing is written except
  possibly an incomplete `~/.config/anna/credentials.json`. Re-running
  `anna-app login --host <url>` is always safe and idempotent.
- If you want to start over cleanly: `anna-app logout` removes the saved
  PAT, then re-run `anna-app login`.
- If the release script fails at any gate, it stops there and leaves the
  project in its last-known-good state — see "Safety" in
  `scripts/post-login-release.sh` for the exact rollback behavior
  (git commit before any ID rewrite).
- If you ever see a typo'd host or wrong account, `anna-app logout` then
  log in again with the correct `--host`.

## 7. Never paste the PAT anywhere

**Do not paste your PAT (personal access token) into this chat, into any
source file, into any log file, or into your shell history if you can
avoid it.** The CLI is designed so you never need to see or type it
directly — `anna-app login` handles the entire token mint-and-store flow
itself. If you ever need to inspect or manage tokens, use the CLI's own
commands instead of handling the raw value:

```bash
anna-app token list      # see your PATs (by id, not by raw value)
anna-app token revoke <id>   # revoke one without ever exposing the value
```

If a command ever explicitly prompts you to paste a token (it shouldn't,
for the device-flow login above), treat that as worth double-checking
you're really talking to the official CLI / official host before
proceeding.
