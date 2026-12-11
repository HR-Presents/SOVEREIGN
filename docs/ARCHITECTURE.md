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

The terminal interface still routes browser, engineering and research through specialized services. The native IPC entry point uses one serialized worker for conversation, voice, memory and exact-scope tasks. It uses the existing executor and verification registry, with progress events and cooperative cancellation at step boundaries. See the [local IPC contract](API_CONTRACT.md).
