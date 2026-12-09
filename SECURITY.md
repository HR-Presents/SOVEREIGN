# Security policy

Development-stage software; not independently audited. Do not use for unrestricted or high-risk execution.

Controls include constrained desktop operations, browser network validation, isolated generated-code execution and outcome checks. Known limitations include unencrypted application-level SQLite storage, heuristic credential detection, browser network hardening gaps, incomplete generalized cancellation and limited behavioral verification. Container isolation is not an absolute security boundary.

Keep credentials, recordings, browser sessions, model weights and private runtime data out of Git. Report vulnerabilities privately to maintainers; do not post secrets or private user data in public issues. A formal security contact and supported-version policy remain pending.
