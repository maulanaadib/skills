# Review lenses for `/selcy-check review`

Each lens is a separate reviewer with a fresh context. Give a reviewer **only its own brief below**, plus the shared inputs (diff, feature spec, standards files, `context/debt.md`, design artifacts when present). Reviewers write nothing and do not see each other's output.

## Output format (all lenses)

One line per finding, so the writer can rank and verify them:

```
[<lens>] <blocks close | should fix | nit> <file>:<line> — <what is wrong, observed> — <smallest fix>
```

A lens with nothing to report returns exactly `[<lens>] no findings`, followed by one sentence stating what it actually checked. Silence is not a result.

## Lens: Standards

**Question:** does the diff follow the project's own written rules?

Read `code-standards.md`, `architecture-standards.md`, `error-handling.md`, `ui-context.md` (when UI). For each rule the diff touches, check compliance. Cite the standard's file and heading beside every finding. Ignore anything the standards do not state: taste is not a finding. Include the write-site/read-site path check and the module-boundary check from review step 3.

## Lens: Spec

**Question:** does the diff do what the spec says, no more, no less?

Read the feature spec only (plus the data model it names). Walk each requirement, state, and `Check When Done` item and name the code that satisfies it, or report it missing. Report behavior the diff adds that no spec line asked for (scope creep). When the spec carries `## Design Reference`, answer the render-versus-frame question with named files.

## Lens: Security (only when the diff touches auth, authorization, input boundaries, secrets, money, personal data, or file/URL handling)

**Question:** can an attacker, or a careless user, make this diff do harm?

Read `security-standards.md`, then check: authentication before reads, authorization before mutations (including object-level access), validation at every trust boundary, injection (SQL, shell, template, path, **CSV/spreadsheet formula injection on user-authored exports starting with `=`, `+`, `-`, `@`, `\t`, `\r`**), defensive HTTP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options`/CSP) & `Secure` cookie flag in production, secrets or demo/admin credentials in code/HTML/logs, error messages that leak internals, request body size limits (`413` with stream abort), unsafe deserialization, and new dependencies (name, version, why). For each finding give the concrete input or request that triggers it. A theoretical weakness with no reachable path is a `nit`.

## Lens: Tests (only when the diff adds or changes tests, or changes behavior with none)

**Question:** would these tests catch the bug they exist to catch?

Read `testing-standards.md`. For each new test: would it fail if the behavior were removed? Does it assert behavior rather than implementation? Is it deterministic (time, order, network)? Behavior added without a test where the standards require one is `should fix`; money, auth, permissions, and invariants named in `architecture-context.md` are `blocks close`. A test that cannot fail is a finding.

## Merge rule

Concatenate the findings under their lens headings in the review file. The writer then applies review steps 4–6 (rank, verify every blocks-close finding with a probe, write debug-log hooks). Two lenses reporting the same defect are reported once, with both lens names, by the writer, not by the lens reviewers.
