from time import perf_counter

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

        print("\nSOVEREIGN: ", end="", flush=True)

        start = perf_counter()
        first_content = None
        parts = []

        for chunk in self.intelligence.stream(message):

            if first_content is None:
                first_content = perf_counter() - start

            parts.append(chunk)
            print(chunk, end="", flush=True)

        answer = "".join(parts).strip()
        generation_time = perf_counter() - start

        print()

        if not answer:
            print("[WARNING] Empty intelligence response.")
            return

        print("\n[STATE] Generating voice...", flush=True)

        start = perf_counter()

        samples, rate = self.synthesis.generate(answer)

        synthesis_time = perf_counter() - start

        if samples is None:
            return

        import sounddevice as sd

        print("[STATE] Speaking...", flush=True)

        sd.play(samples, rate)
        sd.wait()

        print("\n=== TURN METRICS ===")

        if first_content is not None:
            print(f"First content: {first_content:.2f}s")

        print(f"Intelligence: {generation_time:.2f}s")
        print(f"Voice synthesis: {synthesis_time:.2f}s")
        print(f"Spoken duration: {len(samples)/rate:.2f}s")
        print(
            f"Response preparation: "
            f"{generation_time+synthesis_time:.2f}s"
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
            print("Computer control: Not implemented")
            print("Internet research: Not implemented")
            print("Persistent memory: Not implemented")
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

            self.synthesis.stop()
            print("\nSOVEREIGN offline.")


def main():
    Sovereign().run()


if __name__ == "__main__":
    main()
