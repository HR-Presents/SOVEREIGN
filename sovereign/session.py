"""Operations exposed to the native frontend."""

import http.client
import json
from contextlib import closing
from urllib.parse import urlsplit

from sovereign.agent.runtime import execute_scoped, summarize_result
from sovereign.agent.scope import resolve_scope
from sovereign.agent.tools import create_registry
from sovereign.config import settings
from sovereign.intelligence.engine import IntelligenceEngine
from sovereign.memory.context import ContextMemory
from sovereign.memory.runtime import record_outcome, spoken_memory_response
from sovereign.memory.service import MemoryService, parse_memory_command


class RuntimeSession:
    def __init__(self, context=None):
        self.tools = create_registry().describe()
        self.approval_tools = {
            tool["name"] for tool in self.tools if tool["approval_required"]
        }
        self.context_memory = context
        self.intelligence = None
        self.listener = None
        self.recognition = None
        self.synthesis = None
        self.browser_runtime = None

    def close(self):
        if self.browser_runtime is not None:
            self.browser_runtime.close()
            self.browser_runtime = None

    def capabilities(self):
        return {
            "turn_modes": ["chat", "task", "voice", "speaker", "memory", "history", "reset", "models"],
            "scoped_tools": self.tools,
            "voice_activation": "explicit",
            "cancellation": "cooperative",
        }

    def context(self):
        if self.context_memory is None:
            self.context_memory = ContextMemory()
        return self.context_memory

    def models(self):
        endpoint = urlsplit(settings.ollama_url)
        from sovereign.intelligence.client_policy import get_primary_model
        primary_model = get_primary_model()
        ollama = {"name": primary_model, "status": "unavailable"}
        if endpoint.scheme == "http" and endpoint.hostname in {"127.0.0.1", "::1"}:
            try:
                with closing(http.client.HTTPConnection(
                    endpoint.hostname, endpoint.port, timeout=2,
                )) as connection:
                    connection.request("GET", "/api/tags")
                    response = connection.getresponse()
                    if response.status == 200:
                        body = response.read(262145)
                        if len(body) <= 262144:
                            models = json.loads(body)["models"]
                            if isinstance(models, list):
                                names = {
                                    model.get("name") for model in models
                                    if isinstance(model, dict) and isinstance(model.get("name"), str)
                                }
                                ollama["status"] = (
                                    "installed" if primary_model in names else "missing"
                                )
            except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
                pass
        whisper = settings.whisper_directory.glob(
            f"models--Systran--faster-whisper-{settings.whisper_model}/snapshots/*/model.bin"
        )
        return {
            "ollama": ollama,
            "recognition_assets_present": any(path.is_file() for path in whisper),
            "synthesis_assets_present": settings.voice_model.is_file() and settings.voice_library.is_file(),
        }

    def run(self, turn, mode, text, allow):
        voiced = mode == "voice"
        if voiced:
            text = self.transcribe(turn)
            if turn.stop_reason():
                return {"status": turn.stop_reason()}
            if not text:
                return {"status": "no_speech"}
            turn.emit("voice.transcript", text=text)
        if turn.stop_reason():
            return {"status": turn.stop_reason()}

        if mode == "speaker":
            played = self.speak(turn, "Sovereign speaker playback test.")
            return {"status": "completed" if played else "failed"}
        if mode == "models":
            return {"status": "completed", "models": self.models()}
        if mode == "history":
            return {"status": "completed", "tasks": self.context().recent_tasks(limit=50)}
        if mode == "reset":
            if self.intelligence is None:
                self.context().clear_conversation()
            else:
                self.intelligence.reset()
            return {"status": "completed"}

        if mode in ("memory", "voice"):
            memory_command = parse_memory_command(text)
            if memory_command is not None:
                operation, _ = memory_command
                if voiced and operation in ("remember", "forget"):
                    if not allow(turn, text, [operation]):
                        return {"status": turn.stop_reason() or "denied"}
                if turn.stop_reason():
                    return {"status": turn.stop_reason()}
                result = MemoryService(self.context()).execute(memory_command)
                if voiced:
                    self.speak(turn, spoken_memory_response(result))
                return {"status": result["status"], "memory": result}
            if mode == "memory":
                return self.memory_control(text)

        if mode in ("chat", "task", "voice"):
            from sovereign.intelligence.orchestration import plan, execute
            workflow = plan(text)
            if workflow is None:
                from sovereign.intelligence.natural_workflow import natural_plan
                workflow = natural_plan(text, turn)
            if workflow is not None:
                result = execute(turn, text, workflow, allow,
                    lambda step: self.run(turn, "task", step, allow),
                    writer=self.write_workflow_result)
                summary = "Workflow: " + result["status"]
                turn.emit("chat.delta", text=summary)
                if voiced and not turn.stop_reason():
                    self.speak(turn, summary)
                return {**result, "summary": summary}

        if mode in ("chat", "task", "voice"):
            from sovereign.engineering.runtime import route_engineering, run_engineering
            engineering_command = route_engineering(text)
            if engineering_command is not None:
                result = run_engineering(turn, text, engineering_command, allow)
                summary = "Engineering: " + result["status"]
                turn.emit("chat.delta", text=json.dumps(result, ensure_ascii=True))
                if voiced and not turn.stop_reason():
                    self.speak(turn, summary)
                return {**result, "summary": summary}

        if mode in ("chat", "task", "voice"):
            from sovereign.browser.runtime_bridge import (
                BrowserRuntime, route_browser
            )
            browser_command = route_browser(text)

            if browser_command is not None:
                if self.browser_runtime is None:
                    self.browser_runtime = BrowserRuntime()

                result = self.browser_runtime.run(
                    turn, text, browser_command, allow
                )
                status = result["status"]
                record_outcome(
                    self, "autonomous_task",
                    status, status == "completed"
                )
                count = sum(
                    step["status"] == "completed"
                    for step in result["steps"]
                )
                summary = (
                    f"Browser task: {status}. "
                    f"{count} verified steps."
                )
                turn.emit("chat.delta", text=summary)

                if voiced and not turn.stop_reason():
                    self.speak(turn, summary)

                return {**result, "summary": summary}

            from sovereign.desktop.native_workflow import route_desktop, execute_desktop
            command = route_desktop(text)
            if command is not None:
                result = execute_desktop(turn, text, command, allow)
                status = result["status"]
                record_outcome(self, "autonomous_task", status, status == "completed")
                count = sum(s["status"] == "completed" for s in result["steps"])
                summary = f"Notepad task: {status}. {count} verified steps."
                if voiced and not turn.stop_reason():
                    self.speak(turn, summary)
                return {**result, "summary": summary}

        if mode in ("chat", "task", "voice"):
            from sovereign.intelligence.hybrid import route
            routed = route(text)
            if routed is not None:
                return self.hybrid(turn, text, voiced, allow, routed)

        if mode in ("task", "voice"):
            scope = resolve_scope(text)
            if scope is not None:
                actions = [step["tool"] for step in scope]
                if voiced and self.approval_tools.intersection(actions):
                    if not allow(turn, text, actions):
                        status = turn.stop_reason() or "denied"
                        record_outcome(self, "autonomous_task", status)
                        return {"status": status}
                return self.task(turn, text, voiced)
            if mode == "task":
                record_outcome(self, "autonomous_task", "unsupported")
                return {"status": "unsupported"}
        return self.chat(turn, text, voiced)

    def write_workflow_result(self, value):
        from sovereign.desktop.documents import DocumentController
        return DocumentController().write(value)

    def hybrid(self, turn, text, voiced, allow, routed):
        evidence = None
        kind, payload = routed
        if turn.stop_reason():
            return {"status": turn.stop_reason()}
        if kind == "calculation":
            answer = payload
            status = "completed"
        elif kind == "research":
            from sovereign.agent.client_research import DiscoveryResearch
            url, question, deep = payload
            host = urlsplit(url).hostname
            if not allow(turn, text, ["Read up to two HTTPS documents on " + host]):
                return {"status": turn.stop_reason() or "denied"}
            if turn.stop_reason():
                return {"status": turn.stop_reason()}
            turn.state("thinking")
            result = DiscoveryResearch().run(url, question,
                authorize_origin=lambda h,n: h == host and n == 2,
                should_stop=turn.stop_reason, deep=deep)
            if turn.stop_reason():
                return {"status": turn.stop_reason()}
            status = result["status"]
            if status == "evidence_selected" and result.get("quotation_verified") is True:
                answer = result["quotation"] + "\nSource: " + result["source_url"] + "\nQuotation verified; meaning not independently verified."
                evidence = {key: result[key] for key in ("quotation", "source_url", "quotation_verified")}
                status = "completed"
            else:
                answer = "Research did not establish an answer. Status: " + status
        else:
            status = "unsupported"
            answer = "Invalid or unsupported calculation or research request."
        if turn.stop_reason():
            return {"status": turn.stop_reason()}
        turn.emit("chat.delta", text=answer)
        if voiced and not turn.stop_reason():
            self.speak(turn, answer)
        return {"status": turn.stop_reason() or status, "summary": answer, **({"research_evidence": evidence} if evidence is not None else {})}

    def memory_control(self, text):
        command = text.strip().casefold()
        if command not in {
            "memory status", "enable conversation history", "disable conversation history",
            "clear task history",
        }:
            return {"status": "unsupported"}
        memory = self.context()
        if command == "clear task history":
            memory.clear_tasks()
        elif command == "enable conversation history":
            memory.set_history_enabled(True)
        elif command == "disable conversation history":
            memory.set_history_enabled(False)
            if self.intelligence is not None:
                self.intelligence.history.clear()
        return {
            "status": "completed",
            "settings": {
                "saved_memories": memory.count(),
                "conversation_history_enabled": memory.history_enabled(),
            },
        }

    def task(self, turn, text, voiced):
        def progress(state, details):
            if state == "step_result":
                turn.emit("task.step", **details)
            else:
                turn.state(state, **details)

        result = execute_scoped(self, text, stop_reason=turn.stop_reason, progress=progress)
        status = result["status"]
        record_outcome(self, "autonomous_task", status, status == "completed")
        summary = summarize_result(result)
        if voiced and not turn.stop_reason():
            self.speak(turn, summary)
        steps = [
            {key: value for key, value in step.items() if key != "error"}
            for step in result["results"]
        ]
        return {
            "status": status, "task_id": result["task_id"],
            "steps": steps, "summary": summary,
        }

    def transcribe(self, turn):
        from sovereign.audio.listener import DynamicListener
        from sovereign.audio.recognition import SpeechRecognition

        turn.state("initializing_voice")
        if self.listener is None:
            self.listener = DynamicListener()
        if turn.stop_reason():
            return ""
        turn.state("listening")
        try:
            audio = self.listener.listen(
                should_stop=turn.stop_reason,
                on_amplitude=lambda peak: turn.emit("voice.amplitude", peak=peak),
            )
        finally:
            turn.emit("voice.amplitude", peak=0.0)
        if audio.size == 0 or turn.stop_reason():
            return ""
        turn.state("transcribing")
        if self.recognition is None:
            self.recognition = SpeechRecognition()
        if turn.stop_reason():
            return ""
        return self.recognition.transcribe(audio)

    def voice_output(self, turn):
        from sovereign.audio.streaming import StreamingVoice
        from sovereign.audio.synthesis import SpeechSynthesis

        if self.synthesis is None:
            self.synthesis = SpeechSynthesis()
        voice = StreamingVoice(
            self.synthesis, should_stop=turn.stop_reason,
            on_playback=lambda: turn.state("speaking"),
        )
        voice.start()
        return voice

    def speak(self, turn, text):
        if turn.stop_reason():
            return False
        try:
            voice = self.voice_output(turn)
            try:
                voice.submit(text)
                return voice.finish()["segments"] > 0 and not turn.stop_reason()
            finally:
                voice.cancel()
        except Exception:
            if not turn.stop_reason():
                turn.emit("voice.output_failed")
            return False

    def chat(self, turn, text, voiced):
        turn.state("thinking")
        if self.intelligence is None:
            self.intelligence = IntelligenceEngine()
        if turn.stop_reason():
            return {"status": turn.stop_reason()}
        buffer = None
        voice = None
        if voiced:
            from sovereign.audio.streaming import SentenceBuffer

            try:
                voice = self.voice_output(turn)
                buffer = SentenceBuffer()
            except Exception:
                turn.emit("voice.output_failed")
        try:
            if turn.stop_reason():
                return {"status": turn.stop_reason()}
            with closing(self.intelligence.stream(text)) as stream:
                for chunk in stream:
                    if turn.stop_reason():
                        return {"status": turn.stop_reason()}
                    turn.emit("chat.delta", text=chunk)
                    if voice is not None:
                        try:
                            for sentence in buffer.feed(chunk):
                                voice.submit(sentence)
                        except Exception:
                            voice.cancel()
                            voice = None
                            if not turn.stop_reason():
                                turn.emit("voice.output_failed")
            if voice is not None and not turn.stop_reason():
                try:
                    for sentence in buffer.flush():
                        voice.submit(sentence)
                    voice.finish()
                except Exception:
                    if not turn.stop_reason():
                        turn.emit("voice.output_failed")
        finally:
            if voice is not None:
                voice.cancel()
        return {"status": "completed"}
