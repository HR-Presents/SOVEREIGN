# Product status

The active development branch is `feat/backend-autonomy`. The initial audit collected 434 tests, with one empty Win32 enumeration failure. The current regression run passed 448 tests on Windows using portable Python 3.12. The IPC tests use real subprocesses, SQLite and workspace files. Voice control and streaming fixtures also cover synthetic input.

The native Tauri debug executable compiled with Rust 1.100.1, Visual Studio Build Tools 2022 and the Windows 11 SDK. Native WebView2 acceptance verified live Qwen chat, Notepad launch and maximize, memory after application restart, microphone mute and listening activation, speaker playback, Windows Shell tray registration, cooperative cancellation, emergency stop, restart, and cleanup of the Python worker after exit.

Separate Windows checks verified microphone PCM input and digital Kokoro-to-Whisper transcription. Replaying a prompt through the speaker did not register as speech on the microphone. A person speaking through the native app and exercising the tray menu remains the final acceptance check. See the [performance report](PERFORMANCE_REPORT.md).

| Milestone | Acceptance criteria | Status |
| --- | --- | --- |
| 0.1 Integrated Alpha | Windows shell launches and owns the backend. Spoken question produces spoken response. Text and scoped desktop actions return verified results. Memory survives restart. Microphone mute and task cancellation work from the native UI. | Native build and automated native workflows passed. Live spoken interaction and tray menu use are pending. |
| 0.2 Autonomous Intelligence | Unseen browser workflows verify completion across multiple websites. Browser request isolation and teardown are independently validated. Desktop and screen workflows execute within explicit authority. Multi-step cancellation and recovery meet documented limits. | Specialized backend modules exist. Native browser automation, advanced screen understanding and network isolation acceptance are pending. |
| 0.3 Engineering Intelligence | Repository tasks produce reviewed, scoped changes. Generated code runs only in supported isolation. Extension approval, checkpoints and rollback are exercised end to end. | Terminal implementation covers scoped generation, Docker execution, behavioral checks and bounded repair. Versioned extension and rollback workflows are pending. |
| 0.9 Product Beta | A clean Windows 11 Home machine installs, repairs and uninstalls a setup executable. Runtime and model integrity are verified. Client hardware performance and recovery are measured. | Packaging, model provisioning and clean-machine tests are pending. |
| 1.0 Production Release | Acceptance scenarios pass on the target client. Release, security and redistribution reviews are complete and the distribution artifact is approved. | Pending. |

The browser candidate ranking and planner changes from the initial working tree remain in place. The historical benchmark is diagnostic and has not been rerun in this batch. The native interface exposes scoped desktop and workspace operations, memory and local inference. Browser, research and engineering remain terminal capabilities pending safe native integration.
