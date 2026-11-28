# Why we use event sourcing

Event sourcing stores every change as an event instead of overwriting the current state. We chose it
because auditors need a complete history, because replaying events lets us rebuild read models after a
bug, and because the trade-offs (more storage, eventual consistency) are acceptable for this domain.

## Background

The original system used a single relational table per entity. Every update overwrote the previous row,
which made it impossible to answer questions about the past without restoring backups. In contrast,
an event log keeps the full history.

## Trade-offs

Storage grows with every change, projections can lag, and developers must learn new patterns. See the
[reference](reference.md) for the event schema.
