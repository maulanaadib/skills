# Source-Driven API Verification

Hallucinated or version-drifted library APIs (mixing v3 and v4 flags, invented SDK options, deprecated middleware hooks) are a top cause of subtle bugs and wasted build loops. Before writing code against a third-party library, framework, or external API, verify the exact contract against the version actually installed in this project.

## The Four-Step Check

1. **Read the resolved version first — never guess from memory or `^` ranges.**
   Inspect the lockfile (`package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock`, `uv.lock`, `poetry.lock`, `Cargo.lock`, `go.sum`) or the installed package manifest (`node_modules/<pkg>/package.json`, `pip show <pkg>`).
2. **Verify symbols, signatures, and config keys from primary sources in this order:**
   - **Installed types and source** (fastest, 100% version-exact): `.d.ts` files in `node_modules/<pkg>`, Python `.pyi` / source in the virtualenv, Go module cache, or Rust crate source.
   - **Versioned doc tools**: Context7 MCP, vendor docs MCP, or official versioned documentation pinned to the resolved major/minor version.
   - **Existing project usage**: if another module in the repo already calls that library cleanly, follow its verified pattern rather than inventing a second style.
3. **Installed version beats training memory.**
   When memory recalls a method name, hook, or option that is absent from the installed types or versioned docs, trust the installed version. Do not add compatibility shims or fallback branches for methods that do not exist.
4. **Offline or unreadable docs? Probe, never guess.**
   When neither local types nor versioned docs are available for a non-trivial API (auth SDK, payment webhook verification, ORM query builder, framework router), run a tiny one-off runtime probe against the installed package, or stop and record an explicit assumption in `context/progress-tracker.md` under `## Open Questions`.

## When This Gate Is Required vs Skippable

- **Required:** new third-party dependencies, framework routing/middleware/auth APIs, database ORMs and migration tools, payment/email/storage SDKs, CSS/build tooling config, and any API whose major version changed recently.
- **Skippable:** language standard library primitives already exercised by existing tests in the repo.

## Handoff Note

When a feature relies on a non-obvious or version-specific third-party API, list the verified package version and primary source (e.g., `zod@3.24.2 (node_modules/zod/lib/types.d.ts)` or `next@15.2.0 (official docs: async cookies())`) in one line of the Step 7 handoff so `/selcy-check review` does not re-litigate it.
