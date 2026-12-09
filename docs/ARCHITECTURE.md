# Backend architecture

| Package | Responsibility |
|---|---|
| `sovereign/audio` | Capture, speech detection, recognition and synthesis |
| `sovereign/intelligence` | Local model interaction and workload policy |
| `sovereign/agent` | Planning, authorization, workspace and specialized orchestration |
| `sovereign/desktop` | Windows application and document operations |
| `sovereign/browser` | Navigation, observation and research |
| `sovereign/engineering` | Generation, container execution, verification and repair |
| `sovereign/memory` | SQLite preferences and optional conversation persistence |

## Execution principles

Route supported requests, enforce authorization, execute through constrained controllers, observe outcomes and report failures explicitly. Model output and web content are untrusted. Behavioral checks are not security proofs.

The current runtime uses specialized execution paths. A unified task engine, comprehensive cancellation and a versioned frontend interface remain future work.
