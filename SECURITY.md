# Security policy

Development-stage software; not independently audited. Do not use for unrestricted or high-risk execution.

Controls include constrained desktop operations, browser network validation, isolated generated-code execution and outcome checks. Known limitations include unencrypted application-level SQLite storage, heuristic credential detection, browser network hardening gaps, incomplete generalized cancellation and limited behavioral verification. Container isolation is not an absolute security boundary.

The native IPC worker uses inherited anonymous pipes and exposes no control socket. Scoped tasks are independently authorized and verified. Voice mutations require a turn-bound local confirmation, and the scoped executor persists tool and status metadata without raw arguments or evidence. Conversation requests bypass environment proxies and refuse redirects from the configured local model endpoint. Other terminal routes retain their own logging and transport behavior.

Browser DNS validation and Playwright connection establishment are separate operations. The route handler applies a fetch timeout, while response size remains unbounded and operating-system network isolation is unverified. Browser execution is outside the native IPC surface. Cancellation of native operations is cooperative, so an in-flight action may already have changed the system when cancellation is reported.

Keep credentials, recordings, browser sessions, model weights and private runtime data out of Git. Report vulnerabilities privately to maintainers; do not post secrets or private user data in public issues. A formal security contact and supported-version policy remain pending.
