# Performance report

Measured on the development machine during the integrated foundation batch with portable Python 3.12, the repository's local assets and running Ollama Qwen 3.5 2B. These are individual observations from a development session.

| Measured operation | Result |
| --- | ---: |
| Start Python worker and receive IPC health reply | 0.101 s |
| First Qwen request, first text delta / turn completion | 4.983 s / 5.243 s |
| Repeat Qwen request 1, first text delta / turn completion | 0.256 s / 0.522 s |
| Repeat Qwen request 2, first text delta / turn completion | 0.286 s / 0.545 s |
| Load Kokoro CPU synthesis | 0.908 s |
| Synthesize a 2.13-second George sample | 0.901 s |
| Load Whisper Base CPU inference | 0.837 s |
| Transcribe the generated sample from memory | 0.535 s |

The same arithmetic question was used for the three Ollama requests. Each returned the correct answer. Ollama cache state before the first request was uncontrolled. The speech test used synthetic audio resampled to 16 kHz. It excluded microphone, VAD, playback, user reaction time and full spoken-turn latency.

Client hardware validation must measure native cold and warm startup, voice response latency, CPU and RAM use, battery impact, browser resource use, concurrent workloads and long-duration stability. No client hardware measurements have been collected.
