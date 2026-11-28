# ADR guide

## What deserves an ADR

Write one when a decision is costly to reverse, affects several teams or components, or
people keep asking "why did we do it this way?". Examples: database or queue choice,
framework, API style (REST/GraphQL/gRPC), authentication approach, monolith vs services,
hosting, data retention, a significant dependency, coding standards with large impact.

## Statuses

| Status | Meaning |
| --- | --- |
| Proposed | under discussion; open for comments in the pull request |
| Accepted | decided; the team follows it |
| Rejected | considered and declined (keep it: it stops the same debate later) |
| Deprecated | no longer relevant, nothing replaces it |
| Superseded | replaced; must link to the replacing ADR (`Superseded by [12. ...](0012-....md)`) |

## Writing each section

- **Title**: the decision as a short imperative phrase: "Use PostgreSQL for orders", not "Database".
- **Context**: facts and forces, neutral: load, team skills, deadlines, cost, compliance,
  current pain. Link issues, incidents, benchmarks.
- **Options** (MADR): two to four real options, each with honest pros and cons.
- **Decision**: "We will ..." in active voice, with the main reason.
- **Consequences**: what becomes easier, what becomes harder, risks, follow-up work, and
  how to tell later if the decision was wrong.

## Templates

`scripts/adr.py new` writes either:

- `nygard`: `# N. Title`, `Date:`, `## Status`, `## Context`, `## Decision`, `## Consequences`
- `madr`: YAML front matter (`status`, `date`, `deciders`), `# Title`, `## Context and Problem
  Statement`, `## Decision Drivers`, `## Considered Options`, `## Decision Outcome` with
  `### Consequences`, `## Pros and Cons of the Options`

Both are compatible with adr-tools (`NNNN-title.md`, four digits) and log4brains/MADR folders.

## Lint checks

| Check | Severity | Meaning |
| --- | --- | --- |
| filename | error | not `NNNN-lowercase-title.md` (README.md, index.md and template.md are ignored) |
| number-duplicate | error | two files share a number |
| number-gap | info | numbers are missing in the sequence |
| title / title-filename | error / warning | no H1, or H1 does not match the file name |
| status-missing / status-value | error | no status, or not one of the five statuses |
| date-missing / date-format | warning / error | no date, or not YYYY-MM-DD |
| section-missing | error | Context, Decision, Consequences (Nygard) or Context, Considered Options, Decision Outcome (MADR) |
| superseded-link | error | Superseded without a link to the replacement |
| broken-link | error | links to an ADR file that does not exist |
| index-stale | warning | index table differs from the files |
