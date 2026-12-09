from time import perf_counter

from sovereign.memory.runtime import (
    record_outcome,
    spoken_memory_response,
)

from sovereign.config import settings
from sovereign.commands import Command, CommandRouter
from sovereign.uncertainty import UncertaintyDetector
from sovereign.audio.listener import DynamicListener
from sovereign.audio.recognition import SpeechRecognition
from sovereign.audio.synthesis import SpeechSynthesis
from sovereign.intelligence.engine import IntelligenceEngine


class Sovereign:

    def __init__(self):

        print("\n" + "=" * 55)
        print("SOVEREIGN")
        print("Developed by HR-Presents")
        print(f"Version: {settings.version}")
        print("=" * 55)

        startup = perf_counter()

        print("[01] Initializing audio capture...", flush=True)
        self.capture = DynamicListener()

        print("[02] Loading speech recognition...", flush=True)
        start = perf_counter()
        self.recognition = SpeechRecognition()
        print(f"     Ready in {perf_counter()-start:.2f}s")

        print("[03] Loading voice synthesis...", flush=True)
        start = perf_counter()
        self.synthesis = SpeechSynthesis()
        print(f"     Ready in {perf_counter()-start:.2f}s")

        print("[04] Initializing intelligence client...", flush=True)
        self.intelligence = IntelligenceEngine()
        self.router = CommandRouter()
        self.uncertainty = UncertaintyDetector()

        print(f"\nStartup time: {perf_counter()-startup:.2f}s")
        print("Runtime initialized.")


    def respond(self, message):

        from sovereign.audio.streaming import (
            SentenceBuffer,
            StreamingVoice,
        )

        print("\nSOVEREIGN: ", end="", flush=True)

        started = perf_counter()
        first_content = None

        buffer = SentenceBuffer()
        voice = StreamingVoice(self.synthesis)

        voice.start()

        stream = self.intelligence.stream(message)

        try:

            for chunk in stream:

                if first_content is None:
                    first_content = (
                        perf_counter() - started
                    )

                print(chunk, end="", flush=True)

                for sentence in buffer.feed(chunk):
                    voice.submit(sentence)

            generation_time = perf_counter() - started

            for sentence in buffer.flush():
                voice.submit(sentence)

            print()

            metrics = voice.finish()

        except BaseException:

            voice.cancel()
            raise

        finally:

            stream.close()

        print("\n=== STREAMING TURN METRICS ===")

        if first_content is not None:
            print(f"First content: {first_content:.2f}s")

        if metrics["first_audio"] is not None:
            print(
                f"First audio ready: "
                f"{metrics['first_audio']:.2f}s"
            )

        print(
            f"Intelligence stream elapsed: "
            f"{generation_time:.2f}s"
        )

        print(
            f"Voice synthesis: "
            f"{metrics['synthesis_seconds']:.2f}s"
        )

        print(
            f"Spoken duration: "
            f"{metrics['audio_seconds']:.2f}s"
        )

        print(f"Speech segments: {metrics['segments']}")

        print(
            f"Total turn: "
            f"{metrics['total_seconds']:.2f}s"
        )

    def announce(self, message):

        print(f"\nSOVEREIGN: {message}", flush=True)
        self.synthesis.speak(message)

    def handle_input(self, message, spoken=False):

        message = message.strip()

        if not message:
            return True

        command = self.router.classify(message)

        print(
            f"[ROUTER] {command.value.upper()}",
            flush=True,
        )

        if command == Command.EXIT:

            print("[CONTROL] Shutdown requested.")

            try:
                self.announce("Shutting down. Goodbye.")
            finally:
                self.synthesis.stop()

            return False

        if command == Command.RESET:

            self.intelligence.reset()
            self.announce("Conversation cleared.")

            return True

        if command == Command.STATUS:

            print("\n=== SOVEREIGN RUNTIME STATUS ===")
            print(f"Version: {settings.version}")
            print(f"Intelligence: {settings.llm_model}")
            print(f"Recognition: Whisper {settings.whisper_model}")
            print(f"Voice: {settings.voice_name}")
            print("Listening: Dynamic speech detection")
            print("Intelligence provider: Local Ollama")
            print("Computer control: Authorized desktop operations")
            print("Internet research: Source-based local analysis")
            print("Persistent memory: Local SQLite")
            print(
                f"Conversation messages: "
                f"{len(self.intelligence.history)}"
            )

            self.announce(
                "Runtime active. Local voice and "
                "conversation services are initialized."
            )

            return True

        normalized = self.router.normalize(message)

        ambiguous_shutdown = {
            "shut down",
            "shutdown",
            "shut down please",
            "shutdown please",
            "can you shut down",
            "can you shut down please",
            "could you shut down",
            "could you shut down please",
            "please shut down",
            "please shutdown",
        }

        if normalized in ambiguous_shutdown:

            self.announce(
                "Do you mean close Sovereign or shut down "
                "your computer? To close me, say shut down Sovereign."
            )

            return True

        if spoken:

            candidate = self.uncertainty.detect(message)

            if candidate is not None:

                print(
                    f"[UNCERTAIN] Possible command: "
                    f"{candidate.command.value.upper()}"
                )

                print(
                    f"[UNCERTAIN] Text similarity: "
                    f"{candidate.similarity:.3f}"
                )

                alternatives = {
                    Command.EXIT: "/exit",
                    Command.RESET: "/reset",
                    Command.STATUS: "/status",
                }

                alternative = alternatives[candidate.command]

                self.announce(
                    f"Did you mean {candidate.phrase}? "
                    f"Please repeat the command, "
                    f"or type {alternative}."
                )

                return True

        memory_control = message.casefold().strip().rstrip(".!?")

        if memory_control in {
            "enable conversation history",
            "disable conversation history",
            "show task history",
            "clear task history",
            "memory status",
        }:

            import json
            from sovereign.memory.context import ContextMemory

            try:

                if not hasattr(self, "context_memory"):
                    self.context_memory = ContextMemory()

                memory = self.context_memory

                if memory_control == "enable conversation history":

                    memory.set_history_enabled(True)

                    self.announce(
                        "Conversation history is enabled locally."
                    )

                elif memory_control == "disable conversation history":

                    memory.set_history_enabled(False)

                    self.intelligence.reset()

                    self.announce(
                        "Conversation history is disabled. "
                        "Stored conversation turns were cleared."
                    )

                elif memory_control == "show task history":

                    tasks = memory.recent_tasks()

                    print(json.dumps(tasks, indent=2))

                    if tasks:

                        latest = tasks[0]

                        self.announce(
                            f"The latest recorded task was "
                            f"{latest['category'].replace('_', ' ')}. "
                            f"Its outcome was {latest['outcome']}."
                        )

                    else:
                        self.announce("No task history is available.")

                elif memory_control == "clear task history":

                    memory.clear_tasks()

                    self.announce(
                        "Stored task summaries were cleared. "
                        "Diagnostic audit logs are unchanged."
                    )

                else:

                    print(json.dumps({
                        "saved_memories": memory.count(),
                        "conversation_history_enabled":
                            memory.history_enabled(),
                        "recent_tasks": len(memory.recent_tasks())
                    }, indent=2))

                    self.announce(
                        f"I have {memory.count()} saved memories. "
                        f"Conversation history is "
                        f"{'enabled' if memory.history_enabled() else 'disabled'}."
                    )

            except Exception as error:

                print(
                    f"[MEMORY] {type(error).__name__}"
                )

                self.announce(
                    "The memory operation could not be completed."
                )

            return True

        from sovereign.agent.orchestrator import TaskOrchestrator

        if TaskOrchestrator.plan(message) is not None:
            import json

            result = TaskOrchestrator().run(message)

            record_outcome(
                self,
                "desktop_workflow",
                result["status"],
                result["status"] == "completed"
            )

            print(json.dumps(result, indent=2))

            completed = result["completed_steps"]
            total = result["planned_steps"]

            if result["status"] == "completed":
                self.announce(
                    f"Workflow complete. All {total} steps verified."
                )
            else:
                self.announce(
                    f"Workflow stopped. {completed} of {total} "
                    f"steps verified. Status: {result['status']}."
                )

            return True

        from sovereign.browser.service import (
            parse_browser_command,
            BrowserService
        )

        from sovereign.browser.research import (
            ResearchEngine,
            parse_research_command
        )

        from sovereign.agent.research_workflow import (
            ResearchWorkflow,
            parse_research_workflow,
        )

        workflow_task = parse_research_workflow(message)

        if workflow_task is not None:
            import json

            if not hasattr(self, "browser"):
                self.browser = BrowserService()

            result = ResearchWorkflow(
                ResearchEngine(self.browser.engine)
            ).run(workflow_task)

            record_outcome(
                self,
                "research_workflow",
                result["status"],
                result["status"] == "completed"
            )

            print(json.dumps(result, indent=2, ensure_ascii=True))

            if result["status"] == "completed":
                self.announce(
                    "Research workflow complete. "
                    "The report is saved locally and its "
                    "content is verified in Notepad."
                )
            elif result.get("saved_path"):
                self.announce(
                    "The report was saved, but the remaining "
                    "workflow could not be completed."
                )
            else:
                self.announce(
                    "The research workflow stopped before "
                    "a verified report was saved."
                )

            return True

        from sovereign.memory.service import (
            MemoryService,
            parse_memory_command,
        )

        memory_command = parse_memory_command(message)

        if memory_command is not None:

            try:

                if not hasattr(self, "memory_service"):
                    self.memory_service = MemoryService()

                memory_result = self.memory_service.execute(
                    memory_command
                )

                import json as memory_json

                print(memory_json.dumps(
                    memory_result,
                    indent=2,
                    ensure_ascii=True
                ))

                self.announce(spoken_memory_response(memory_result))

            except Exception as error:

                print(
                    f"[MEMORY] {type(error).__name__}: {error}"
                )

                self.announce(
                    "The memory operation could not be completed."
                )

            return True

        research_command = parse_research_command(message)

        if research_command is not None:

            import json

            if not hasattr(self, "browser"):
                self.browser = BrowserService()

            question, urls = research_command

            try:

                result = ResearchEngine(
                    self.browser.engine
                ).run(question, urls)

                record_outcome(
                    self, "research", result["status"], False
                )

                print(json.dumps(
                    result,
                    indent=2,
                    ensure_ascii=True
                ))

                if result["status"] == "evidence_available":

                    count = len(result["findings"])

                    self.announce(
                        f"Research complete. "
                        f"I found {count} findings with "
                        "matching source quotations. "
                        "The evidence is displayed in the terminal."
                    )

                else:
                    self.announce(
                        "I could not establish sufficient "
                        "evidence for this research."
                    )

            except Exception as error:

                record_outcome(self, "research", "failed")
                print(f"[RESEARCH ERROR] {error}")

                self.announce(
                    "The research operation could not be completed."
                )

            return True

        browser_command = parse_browser_command(message)

        if browser_command is not None:

            import json

            if not hasattr(self, "browser"):
                self.browser = BrowserService()

            try:

                result = self.browser.execute(browser_command)

                browser_verified = (
                    result.get("navigation_verified") is True
                )

                record_outcome(
                    self,
                    "browser",
                    "completed" if browser_verified else "unverified",
                    browser_verified
                )

                print(json.dumps({
                    key: value
                    for key, value in result.items()
                    if key not in {"text", "links"}
                }, indent=2))

                if result.get("closed"):
                    self.announce("Browser closed.")

                else:

                    print("\\n=== PAGE CONTENT ===")
                    print(result.get("text", "")[:4000])

                    print("\\n=== DISCOVERED LINKS ===")

                    for link in result.get("links", [])[:15]:
                        print(link["text"], link["url"])

                    if result.get("content_available"):
                        self.announce(
                            "Page loaded. Readable content is available."
                        )
                    else:
                        self.announce(
                            "The page has no readable content."
                        )

            except Exception as error:

                record_outcome(self, "browser", "failed")
                print(f"[BROWSER ERROR] {error}")

                self.announce(
                    "The browser operation could not be completed."
                )

            return True

        from sovereign.engineering.engine import (
            EngineeringEngine,
            parse_engineering_command
        )

        engineering_command = parse_engineering_command(
            message
        )

        if engineering_command is not None:

            import json

            instruction, filename = engineering_command

            try:

                result = EngineeringEngine().create(
                    instruction,
                    filename
                )

                record_outcome(
                    self,
                    "engineering",
                    "completed" if result.get("file_verified") is True
                    else "unverified",
                    result.get("file_verified") is True
                )

                print(json.dumps(result, indent=2))

                if result["file_verified"]:

                    self.announce(
                        "Python source created and syntax "
                        "validated. The program has not "
                        "been executed."
                    )

                else:

                    self.announce(
                        "Source creation could not be verified."
                    )

            except Exception as error:

                record_outcome(self, "engineering", "failed")
                print(f"[ENGINEERING ERROR] {error}")

                self.announce(
                    "The programming task could not be completed."
                )

            return True

        from sovereign.agent.document_tasks import (
            parse_document_task,
            DocumentTaskService
        )

        document_task = parse_document_task(message)

        if document_task is not None:

            from sovereign.agent.executor import AutonomousAgent
            from uuid import uuid4
            import json

            task_id = uuid4().hex
            audit = AutonomousAgent().audit

            audit({
                "task_id": task_id,
                "event": "document_started",
                "destination": document_task["destination"]
            })

            try:
                result = DocumentTaskService().execute(document_task)

            except Exception as error:

                audit({
                    "task_id": task_id,
                    "event": "document_failed",
                    "error_type": type(error).__name__
                })

                record_outcome(self, "document", "failed")
                print(f"[DOCUMENT ERROR] {error}")

                if isinstance(error, FileExistsError):
                    self.announce(
                        "That file already exists. "
                        "Please choose a different filename."
                    )
                elif isinstance(error, PermissionError):
                    self.announce(
                        "The destination is protected. "
                        "I did not intentionally overwrite existing content."
                    )
                else:
                    self.announce(
                        "I could not complete the document. "
                        "Check the execution details."
                    )

                return True

            document_verified = (
                result.get("file_verified") is True
                or result.get("content_verified") is True
            )

            record_outcome(
                self,
                "document",
                "completed" if document_verified else "unverified",
                document_verified
            )

            audit({
                "task_id": task_id,
                "event": "document_result",
                "evidence": result
            })

            print(json.dumps(result, indent=2))

            if result.get("content_verified") is True:
                self.announce(
                    "The document is written in Notepad and verified."
                )

            elif result.get("file_verified") is True:
                self.announce(
                    "The document is saved in your local workspace."
                )

            else:
                self.announce(
                    "The operation was attempted, but verification failed."
                )

            return True

        from sovereign.agent.policy import parse_desktop_command

        desktop_command = parse_desktop_command(message)

        if desktop_command is not None:

            from sovereign.desktop.service import DesktopService
            from datetime import datetime
            from uuid import uuid4
            import json

            operation, app = desktop_command
            task_id = uuid4().hex

            audit_path = (
                settings.log_directory
                / "desktop_audit.jsonl"
            )

            audit_path.parent.mkdir(
                parents=True, exist_ok=True
            )

            def audit(event, **details):
                record = {
                    "timestamp": datetime.now().astimezone().isoformat(),
                    "task_id": task_id,
                    "event": event,
                    "application": app,
                    "operation": operation,
                    **details
                }

                with audit_path.open(
                    "a", encoding="utf-8"
                ) as file:
                    file.write(json.dumps(record) + "\n")

            print(
                "[DESKTOP] Executing routine operation...",
                flush=True
            )

            audit("action_started")

            try:
                result = DesktopService().execute(message)
            except Exception as error:
                record_outcome(self, "desktop", "failed")

                audit(
                    "action_failed",
                    error=str(error)
                )

                self.announce(
                    f"I could not {operation} {app}. "
                    f"{error}"
                )

                return True

            record_outcome(
                self,
                "desktop",
                "completed" if result.get("window_verified") is True
                else "unverified",
                result.get("window_verified") is True
            )

            audit("action_result", evidence=result)

            print(json.dumps(result, indent=2))

            if result.get("window_verified"):

                responses = {
                    "open": f"{app} is open.",
                    "focus": f"{app} is now in focus.",
                    "minimize": f"{app} is minimized.",
                    "maximize": f"{app} is maximized.",
                    "restore": f"{app} is restored."
                }

                self.announce(responses[operation])

            else:
                self.announce(
                    f"I attempted to {operation} {app}, "
                    "but could not verify the result."
                )

            return True

        self.respond(message)

        return True

    def run(self):

        try:

            self.synthesis.speak(
                "Sovereign initialized. Ready when you are."
            )

            print("\nCONTROLS")
            print("Enter   : Speak")
            print("Text    : Type a message")
            print("/status : Runtime information")
            print("/reset  : Clear conversation")
            print("/exit   : Shut down Sovereign")
            print("Voice commands are enabled.")

            while True:

                try:

                    message = input(
                        "\nSOVEREIGN > "
                    ).strip()

                    spoken = not bool(message)

                    if spoken:

                        print(
                            "[STATE] Listening...",
                            flush=True,
                        )

                        audio = self.capture.listen()

                        if audio.size == 0:
                            print("No speech detected.")
                            continue

                        print(
                            "[STATE] Understanding...",
                            flush=True,
                        )

                        start = perf_counter()

                        message = self.recognition.transcribe(
                            audio
                        )

                        elapsed = perf_counter() - start

                        if not message:
                            print("No speech detected.")
                            continue

                        print(f"YOU: {message}")
                        print(
                            f"Recognition: {elapsed:.2f}s"
                        )

                    if not self.handle_input(
                        message, spoken=spoken
                    ):
                        break

                except KeyboardInterrupt:

                    self.synthesis.stop()

                    print(
                        "\n[INTERRUPTED] "
                        "Current operation stopped."
                    )

                except EOFError:

                    break

                except Exception as error:

                    self.synthesis.stop()

                    print(
                        f"\n[ERROR] "
                        f"{type(error).__name__}: {error}"
                    )

        finally:

            try:
                if hasattr(self, "browser"):
                    self.browser.engine.close()
            finally:
                self.synthesis.stop()

            print("\nSOVEREIGN offline.")


def main():
    Sovereign().run()


if __name__ == "__main__":
    main()
