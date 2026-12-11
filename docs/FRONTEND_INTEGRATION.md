# Frontend integration

Use Tauri v2, Rust, React, TypeScript and Vite under `frontend/`. The local and remote `feat/sovereign-desktop-frontend` refs were checked at `f5ae585` and contained no frontend source.

Proposed workspaces: Intelligence, Operations, Research, Engineering, Memory and System.

Launch the backend from the native process with redirected stdin and stdout. Use the versioned [local IPC contract](API_CONTRACT.md) for requests, events and errors. Automated contract tests start and control a real Python subprocess. Audio capture and live Ollama inference require separate acceptance tests.

Map the Pulse to observed turn state and input amplitude. Derive idle, cancelled and error presentation from terminal results and connection state. Release the microphone only after the worker leaves the capture path. Display permission prompts in a trusted application view.

Keep the worker's pipes and process handle inside the native layer. Route only documented methods from the bundled frontend. On shutdown, close intake and use a bounded grace period before stopping the owned child tree. Treat a failed or lost call as an unknown outcome until independently inspected.

The native host adds `native_tray_registered` to its health reply using the Windows Shell icon lookup. This field belongs to the Tauri bridge. The Python pipe response remains unchanged.
