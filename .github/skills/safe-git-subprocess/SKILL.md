---
name: "safe-git-subprocess"
description: "USE FOR: implementing or modifying Git CLI invocation, diff parsing, branch/commit resolution, or URL logging in ctxguard. DO NOT USE FOR: pure AST parsing or token math."
---

# Safe Git Subprocess Execution Pattern

When running `git` against any local repository (which may be untrusted or cloned from an external PR):

1. **Never pass `shell=True`** and never interpolate branch names, commit SHAs, or file paths into shell strings. Always invoke `["git", ...]` with `subprocess.run(..., shell=False, check=False, capture_output=True, text=True, timeout=...)`.
2. **Disable executable config hooks on every invocation** by prepending explicit `-c` flags right after `git`:
   - `-c` `protocol.file.allow=never`
   - `-c` `core.fsmonitor=false`
   - `-c` `core.hooksPath=<os.devnull>` (`/dev/null` on POSIX, `NUL` on Windows)
   - `-c` `diff.external=`
   - `-c` `gpg.program=false`
   - `-c` `credential.helper=`
3. **Pass `--` separator** before user-supplied paths or refs wherever supported to prevent flag injection (e.g., a malicious filename named `--output=evil`).
4. **Sanitize Git URLs before logging or error emission**: Strip `username:password@` userinfo and mask query parameters matching `token`, `access_token`, `private_token`, `oauth_token`, or `key` with `***`.
5. **Enforce workspace containment**: Resolve all file paths returned by `git diff --name-only -z` using NUL-byte splitting (never newline splitting) and confirm `(workspace_root / rel).resolve().is_relative_to(workspace_root.resolve())`.
