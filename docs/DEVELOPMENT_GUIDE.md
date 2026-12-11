# Development guide

The backend uses Python 3.12 on Windows. The desktop frontend lives under `frontend/` and uses Tauri v2, Rust, React, TypeScript and Vite. Use the [installation guide](INSTALLATION.md) for backend and model setup. Windows native builds require Rust for the MSVC target, Microsoft C++ Build Tools, the Windows SDK and WebView2. [Tauri Windows prerequisites](https://v2.tauri.app/start/prerequisites/#windows)

## Run the backend and test suite

```powershell
.\.venv\Scripts\python.exe -m sovereign.main
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

If a virtual environment was copied from another machine or its base interpreter is missing, provision a working Python 3.12 environment before running the terminal or native host. The native development host accepts an absolute `SOVEREIGN_DEV_PYTHON` executable path when an alternative local environment is needed.

## Run the desktop

```powershell
Set-Location frontend
npm ci
npm run build
npm run tauri dev
```

`npm run build` type-checks and compiles the web assets. `npm run tauri dev` builds and starts the native host. It starts the Python worker after the bundled local frontend connects. The host owns the worker in a Windows Job object, sends shutdown on exit and stops the process tree if the worker exceeds its grace period.

Use Intelligence for chat and one-shot voice, Operations for exact-scope tasks, Memory for saved facts and System for local status and privacy settings. Research and Engineering still use the terminal interface. The native [local IPC contract](API_CONTRACT.md) defines available methods and authority.

From the repository root, run the browser smoke test after building the frontend. It uses Playwright Chromium and exercises the built React client against the real Python subprocess through a test transport.

```powershell
.\.venv\Scripts\python.exe -m tests.smoke_frontend
.\.venv\Scripts\python.exe -m tests.benchmark_runtime_ipc
```

For native acceptance, build the debug application with bundled web assets and run the WebView2 smoke test from the repository root in an interactive Windows session. The test uses an isolated WebView profile and SQLite state under `logs/`.

```powershell
Push-Location frontend
npm run tauri build -- --debug --no-bundle
Pop-Location
.\.venv\Scripts\python.exe -m tests.smoke_native_windows frontend/src-tauri/target/debug/sovereign-desktop.exe
```

The smoke test covers the Windows host and Python worker. Add `--voice` when someone is ready to speak the test prompt at the microphone. Verify system tray menu behavior with the desktop open. [Playwright WebView2 testing](https://playwright.dev/python/docs/webview2)
