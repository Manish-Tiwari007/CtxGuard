# CtxGuard Project Constitution

This constitution defines non-negotiable engineering laws loaded into every Spec Kit planning, analysis, and implementation phase.

## Article I: Security and Isolation First
1. Target repositories are treated as untrusted input. No tool command may execute hooks, external diff drivers, or config-defined binaries from a scanned repository.
2. Workspace file reads and MCP endpoints must resolve canonical paths and reject any path or symlink escaping the configured workspace root.
3. Secret redaction must run enabled by default on context output and must never print unmasked candidate secrets in diagnostics or errors, while transparently documenting that pattern scanning is not an authorization boundary.

## Article II: Offline-Capable Determinism
1. Context packing (`pack`), token/cost estimation (`budget`), and heuristic dependency auditing (`check --offline`) must execute cleanly with zero internet connectivity.
2. Output ordering and token budgeting must be deterministic across identical repository states and runs.

## Article III: Minimal Dependencies and Strict Typing
1. Python 3.11+ is the baseline runtime with strict static typing (`mypy --strict`) and zero lint errors (`ruff`).
2. Core domain logic must remain independent of CLI rendering and MCP transport so every core module is directly unit-testable.
3. Heavyweight native toolchains (Node.js, Rust, browser engines) must not be required at runtime.

## Article IV: Test-First Verification
1. Every user story, CLI exit code, and security invariant requires automated `pytest` coverage written before or alongside implementation.
2. Regression tests for path traversal, flag injection (`--`), `.git/config` isolation, and URL credential scrubbing are mandatory release blockers.

## Article V: Honest Scope and Supply-Chain Hygiene
1. Package releases are published exclusively via GitHub Actions PyPI Trusted Publishing (OIDC) without stored API tokens.
2. AI-assisted dependency checks (`check`) must never install, import, or execute untrusted target packages.
