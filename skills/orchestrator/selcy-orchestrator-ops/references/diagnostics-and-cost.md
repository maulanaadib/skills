# Stuck-Run Forensics, Integration-DB Hygiene, Cost Attribution, and Triage Recovery

On-demand operational procedures for `selcy-orchestrator-ops`.

## Diagnosing a Stuck Run via the OpenCode Session Database

Follow the session database rather than log tails alone. OpenCode stores sessions in `~/.local/share/opencode/opencode.db`:

- **Resolve the session table dynamically by columns, never by a hardcoded versioned table name:** older OpenCode releases named the table `session_v2`; OpenCode v2.4.4+ names it `session`. Query `sqlite_master` for the table carrying `title`, `directory`, `tokens_input`, `tokens_output`, and `tokens_cache_read` (the exact column-based resolution `../scripts/session-cost.py` implements). Group by `directory` rather than joining `project.name`, which is not reliably populated.
- Use a heredoc Python query (`python3 - <<'EOF' ... EOF`) rather than inline `python3 -c` when security scanners reject nested inline executable strings.
- **Session-ID routing:** an interrupted worker turn leaves its build `ses_<id>` in the card comments. The next tick must **resume** (`opencode run --session <id>`), never fork a sibling (`-r1`, `-build2`). If a duplicate was already forked, the card comment naming the original build session is the tiebreaker.
- **Working-tree discipline while a session is alive:** never run `git stash`, `git checkout`, or file edits inside a live builder's directory. Confirm with `ps` that the `opencode run` process has actually exited before trusting an `EXIT=` string in a transcript (subshells inside the run print their own `EXIT=` lines). To inspect a clean baseline while a builder is running, clone to a separate scratch directory.

## Shared Dev-Database Hygiene (Integration-Test Pitfall)

Integration suites writing against a shared local database container (e.g. live Postgres) accumulate `open`-state rows across runs, causing subsequent sweeps (such as N+1 cron/queue sweeps) to time out and masquerade as flaky failures in unrelated features.

1. **Isolate before calling a test flaky:** if the failing test passes in isolation but fails during the full suite, suspect cross-file DB contention or leftover row accumulation rather than application logic.
2. **`--fileParallelism=false` turning green is a diagnostic, not a fix.** Record it as a contention signal, inspect whether tests lack teardown, and clean leaked tables explicitly before gate runs (after confirming no test depends on pre-seeded state):
   ```bash
   docker exec <pg-container> psql -U <user> -d <db> -c "DELETE FROM queue_runs WHERE status='open'; DELETE FROM orders;"
   ```
3. Record any required pre-gate DB cleanup command in the card comments so subsequent stateless worker ticks run it automatically.

## Attributing Token Spend by Stage and Feature (`session-cost.py`)

A slow loop tempts structural shortcuts — dropping `@selcy-check review`, merging review/test into the build session, or deferring tests to project end. Always measure spend before proposing any loop change:

```bash
python3 <skill-dir>/scripts/session-cost.py "<project-dir>"              # group by stage (build / review / test / probe)
python3 <skill-dir>/scripts/session-cost.py                             # compare across all projects
python3 <skill-dir>/scripts/session-cost.py "<project-dir>" --feature   # group by two-digit feature NN
python3 <skill-dir>/scripts/session-cost.py --feature 04 "<project-dir>"
```

### What `session-cost.py` Flags

1. **Repeated build sessions for one feature (`feat-04`, `feat-04-r1`, `-build2`):** proves the resume contract broke. The cost leak is sibling re-reads of the bundle, not the loop's verification architecture — fix session resumption rather than cutting review or test stages.
2. **Repeated review rounds (`-review` x3+):** each review re-reads the diff and standards; 3+ rounds signal findings that were only partially patched.
3. **Chronically under-run test sessions:** e.g. one review per feature alongside only one test session across the project — verify session counts directly and report skipped test stages explicitly so the engineer decides whether to accept the gap.
4. **`unattributed` row in `--feature` mode:** exposes sessions spawned without the two-digit `NN` title join key rather than silently shrinking the total.

### Evidence Rule on the "4–5x" Build-Spend Hypothesis

Treat *"build consumes ~4–5x review and test combined"* strictly as an **open hypothesis**, never a universal fact:
- Never cite `"4–5x"` without running `session-cost.py` on the real orchestrated project and showing the table underneath it (and never cite it on a project that has not run yet).
- If a project's table shows build spend at or below review + test, report that the hypothesis does not hold for this project.
- **Never use cost tables — per-stage or per-feature — to justify dropping independent review or test stages.** Verification is what catches half-built features; rework from broken session resumption is where waste lives.

## Returning a `triage` Card to the Board

When a card blocks more than twice on the same reason, Hermes moves it to `triage` (`block_loop_detected`). Standard CLI subcommands (`unblock`, `promote`, `claim`, `reclaim`, `schedule`) all reject `triage` status. Once the underlying blocker is genuinely resolved, restore the card to `ready` directly in the board SQLite database, resolving the path via `HERMES_KANBAN_ROOT` or `~/.hermes/kanban`:

```bash
python3 - <<'EOF'
import os, pathlib, sqlite3, sys

root = pathlib.Path(
    os.environ.get("HERMES_KANBAN_ROOT", os.path.expanduser("~/.hermes/kanban"))
)
db_path = root / "boards" / "<project-slug>" / "kanban.db"
if not db_path.is_file():
    sys.exit(f"Kanban database not found at {db_path}")

con = sqlite3.connect(db_path)
con.execute("UPDATE tasks SET status='ready' WHERE id=?", ("<card-id>",))
con.commit()
con.close()
EOF
```

The card retains its full comment thread and recorded session IDs; the gateway dispatcher claims it on the next 60-second tick without restarting any service.
