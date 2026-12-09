# Frontend integration

Proposed stack: Tauri v2, Rust, React, TypeScript and Vite. Develop under `frontend/` on `feat/sovereign-desktop-frontend`.

Proposed workspaces: Intelligence, Operations, Research, Engineering, Memory and System.

The backend is currently terminal-driven. REST, WebSocket and native IPC contracts are not yet implemented. Use typed adapters with clearly labeled fixtures until a real interface is available.

Proposed event families: runtime capabilities, voice activity, transcription, response streaming, task lifecycle, permission requests, verification, cancellation and system metrics.

Expose microphone state and authorization clearly. Never fabricate telemetry or execution results. Backend policy enforcement must remain authoritative. Emergency cancellation is a requirement, not an existing universal capability.
