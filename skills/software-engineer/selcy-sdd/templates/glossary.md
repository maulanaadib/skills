# Domain Glossary

Shared vocabulary for this product. Builders, reviewers, and new chats use these exact names in code, APIs, database tables, and UI copy — never invent synonyms mid-feature.

| Term | Exact meaning in this product | Never confuse with | Canonical owner |
| --- | --- | --- | --- |
| `<TERM>` | `<ONE_LINE_DEFINITION>` | `<NEAR_SYNONYM_TO_AVOID>` | `data-model.md` / `product-context.md` |

## Rules

- Add a row whenever two words could plausibly refer to the same concept (e.g. `Workspace` vs `Organization` vs `Account`, `Invoice` vs `Payment` vs `Settlement`, `Active User` vs `Seat`).
- Changing an existing term's meaning is a contract change — settle it with `/selcy-grill`, update this file, and run `/selcy-sync` so specs using the old meaning are flagged.
