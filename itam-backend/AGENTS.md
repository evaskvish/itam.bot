# ITAM.BOT Backend
Read docs/NEXT_SESSION.md first when resuming, then docs/PROJECT_CONTEXT.md and docs/STATUS.md before changes; use targeted reads.
Backend only. No LMS, learning paths, skill ratings or BRS coupling. XP measures involvement.
Source priority: owner request, provided PDF, documented assumptions. Keep unconfirmed content labelled.
Use PostgreSQL and migrations; never claim SQLite proves concurrency. Lock activity before registration/checkin mutations. DB constraints/triggers protect invariants too.
Protect Telegram identity, session digests and private profiles; never log tokens or request bodies.
Run pytest with isolated PostgreSQL, ruff, mypy and dependency audit before delivery. Record actual results.
No external deploy, push, paid API, production DB or live notification without explicit authorization.
Update status/decisions with material changes; preserve the complete innovation backlog.
