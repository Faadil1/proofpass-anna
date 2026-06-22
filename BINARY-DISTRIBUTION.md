# BINARY-DISTRIBUTION — ProofPass claim-audit Executa

This document prepares the exact values that will be needed in the Anna
platform's Tool → Distribution configuration, once real GitHub Release
binary assets exist. **No release has been created yet.** Nothing below
should be entered into the Anna platform until the URLs are real.

## Immutable identity (do not change)

```yaml
tool_id: tool-faadil-claim-audit-zx7usfbg
version: 1.0.0
executa_id: 1068
visibility: app_bundled   # MUST remain app_bundled or public, NEVER private
```

> Per the organizer guide: if visibility reverts to `private` (a known
> platform quirk on re-opening the Edit page), it must be manually
> changed back to `app_bundled` or `public` before saving — a private
> Tool cannot be invoked by other users' Apps.

## Current packaging status

```yaml
package_binary.sh: created, executable, follows the guide's exact archive format
local_linux_x86_64_build: BLOCKED in this sandbox (uv-specific network/fetch timeout fetching PyInstaller; see evidence/binary-release/02-BLOCKER-uv-pyinstaller-fetch.log for full diagnosis — confirmed NOT an allowlist or DNS issue via direct curl/pip checks)
github_actions_workflow: created (.github/workflows/build-claim-audit-binary.yml), NOT pushed, NOT run
github_release: does not exist yet
binary_archives: none built successfully yet (Phase 3 blocked)
```

## Platform Tool configuration — values to fill in (TEMPLATE ONLY, not real yet)

The table below shows the **shape** of what each field will need, using
explicit placeholders. Do not paste these placeholder rows into the Anna
platform — they will fail or silently misconfigure the Tool. Replace
every `<...>` only after the real GitHub Release exists.

| Platform | Direct GitHub Release URL | SHA-256 | Size | Entrypoint | Format |
|---|---|---|---|---|---|
| macOS ARM64 (Apple Silicon) | `<pending — no Release exists>` | `<pending>` | `<pending>` | `bin/tool-faadil-claim-audit-zx7usfbg` | `tar.gz` |
| macOS x86_64 (Intel) | `<pending — no Release exists>` | `<pending>` | `<pending>` | `bin/tool-faadil-claim-audit-zx7usfbg` | `tar.gz` |
| Linux x86_64 | `<pending — no Release exists>` | `<pending>` | `<pending>` | `bin/tool-faadil-claim-audit-zx7usfbg` | `tar.gz` |

The entrypoint value above (`bin/tool-faadil-claim-audit-zx7usfbg`) is
already fixed and correct — it follows directly from the immutable
`tool_id` and the archive layout the script produces (`bin/$TOOL_ID`
inside the `.tar.gz`), independent of when the Release is created.

## Expected Release tag and asset naming (once a Release exists)

Following the guide's convention exactly:

```text
Tag:    claim-audit-v1.0.0
Assets:
  tool-faadil-claim-audit-zx7usfbg-darwin-arm64.tar.gz
  tool-faadil-claim-audit-zx7usfbg-darwin-arm64.tar.gz.sha256
  tool-faadil-claim-audit-zx7usfbg-darwin-x86_64.tar.gz
  tool-faadil-claim-audit-zx7usfbg-darwin-x86_64.tar.gz.sha256
  tool-faadil-claim-audit-zx7usfbg-linux-x86_64.tar.gz
  tool-faadil-claim-audit-zx7usfbg-linux-x86_64.tar.gz.sha256
```

The eventual real URL shape (once the repo, fork, and Release exist)
will be:

```text
https://github.com/<github-username>/<repo-name>/releases/download/claim-audit-v1.0.0/tool-faadil-claim-audit-zx7usfbg-<platform>.tar.gz
```

This is shown as a **shape**, not a real link — `<github-username>` and
`<repo-name>` are not filled in because no fork/repo has been designated
for this binary-release workflow yet, and filling them in before a real
Release exists would create a URL that resolves to nothing or to the
wrong place.

## Manual steps still required (none of these have been done)

1. Push this repository (or a fork of it) to GitHub with write access.
2. Resolve the Phase 3 local-build blocker (or accept that the matrix
   workflow's `ubuntu-latest` runner may simply work where this sandbox's
   `uv` did not — GitHub-hosted runners have a different, typically more
   reliable network path to PyPI than this sandbox).
3. Manually trigger `Build claim-audit binaries` via
   `Actions → Run workflow` on the branch with these committed changes.
4. After a successful `build` job run, create and push a tag
   `claim-audit-v1.0.0` pointing at that same commit, then re-dispatch
   the workflow against that tag ref so the gated `release` job runs and
   creates the actual GitHub Release. (The `release` job is intentionally
   gated on `startsWith(github.ref, 'refs/tags/')` so a Release cannot be
   created by an ordinary branch dispatch alone.)
5. Once the Release and its assets are real, fill in the table above
   with the actual URLs, real SHA-256 values (from the `.sha256` files
   the workflow uploads), and real sizes — then transcribe those into
   the Anna platform's Tool → Distribution → Binary configuration.
6. Switch the Tool's Distribution Type to `Binary` on the platform, add
   the three platform entries, save, and confirm Visibility is still
   `app_bundled` or `public` (re-check after save, per the known
   reset-to-private quirk).
7. On the local Agent: delete the existing `Local` installation of this
   Tool in `More → Agents → Details`, then `Install Essentials` to force
   a reinstall via the new Binary distribution path. Confirm it shows
   `Binary` / `Running`, not `Not Installed`.

## What this document explicitly does NOT do

- It does not contain any fabricated or guessed GitHub Release URL.
- It does not claim a binary was successfully built in this session —
  Phase 3 is honestly blocked; see `evidence/binary-release/`.
- It does not change Visibility, Distribution Type, or any other
  platform-side Tool configuration — that remains a manual step for
  whoever has access to the Anna platform Tool edit page for
  `tool-faadil-claim-audit-zx7usfbg`.
