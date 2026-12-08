from time import perf_counter

from sovereign.config import settings
from sovereign.audio.capture import AudioCapture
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
        self.capture = AudioCapture()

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

    def run(self):

        self.synthesis.speak(
            "Sovereign initialized. Ready when you are."
        )

        print("\nCONTROLS")
        print("Enter : Speak")
        print("Text  : Type a message")
        print("/reset: Clear conversation")
        print("/exit : Shut down")

        while True:

            try:

                command = input("\nSOVEREIGN > ").strip()

                if command.lower() == "/exit":
                    break

                if command.lower() == "/reset":
                    self.intelligence.reset()
                    print("Conversation cleared.")
                    continue

                if command:
                    self.respond(command)
                    continue

                print("[STATE] Listening...", flush=True)

                audio = self.capture.record()

                print("[STATE] Understanding...", flush=True)

                start = perf_counter()

                message = self.recognition.transcribe(audio)

                elapsed = perf_counter() - start

                if not message:
                    print("No speech detected.")
                    continue

                print(f"YOU: {message}")
                print(f"Recognition: {elapsed:.2f}s")

                self.respond(message)

            except KeyboardInterrupt:
                self.synthesis.stop()
                print("\n[INTERRUPTED] Current operation stopped.")

            except Exception as error:
                self.synthesis.stop()
                print(f"\n[ERROR] {type(error).__name__}: {error}")

        self.synthesis.stop()
        print("\nSOVEREIGN offline.")


def main():
    Sovereign().run()


if __name__ == "__main__":
    main()
