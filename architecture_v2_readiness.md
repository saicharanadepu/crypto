# Architecture V2 deployment gates
Production remains on the legacy ledger until every gate passes.

1. Provision dedicated PostgreSQL shadow database and persistent worker. Configure credentials through hosting secrets, never Git.
2. Apply trade_store_v2.sql using an administrative connection; configure least-privilege worker and read-only dashboard roles.
3. Run migration preflight against a pinned repository revision. Resolve conflicts without deleting historical evidence.
4. Preserve the legacy ledger unchanged. Initialize paper_trade_fresh_v2 empty, with a documented activation timestamp; historical reconciliation is optional and must not block fresh-ledger deployment.
5. Implement and validate original-venue mapping, closed one-minute reconciliation, durable scan checkpoints, active strategy uniqueness, and restart recovery.
6. Connect the worker and dashboard in shadow mode. Verify price freshness, all supported assets and timeframes, and compare execution rules against legacy on identical synthetic inputs; do not require historical trade-count parity for a fresh ledger.
7. Run complete regression, database concurrency tests, outage recovery and measured UI/worker benchmarks.
8. Freeze legacy writes briefly, retain a final legacy snapshot, verify fresh-ledger activation and switch readers/writers together. Never run two authoritative writers.
9. Retain legacy snapshots and database backup. Rollback requires exporting and validating post-cutover changes before restoring legacy writers.
10. Monitor discrepancies, lag, coverage, and errors before retiring legacy infrastructure.

No live deployment is authorized by this document alone. No real-money orders.
