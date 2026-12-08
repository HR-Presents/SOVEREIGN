from time import perf_counter

from sovereign.audio.listener import DynamicListener
from sovereign.audio.recognition import SpeechRecognition


def main():

    print("=" * 55)
    print("SOVEREIGN - DYNAMIC LISTENER DIAGNOSTIC")
    print("=" * 55)

    start = perf_counter()

    listener = DynamicListener()
    recognition = SpeechRecognition()

    print(f"Initialization: {perf_counter()-start:.3f}s")

    tests = [
        (
            "Short sentence",
            "Say: Hello Sovereign."
        ),
        (
            "Long sentence",
            "Say: Sovereign is my personal artificial "
            "intelligence assistant running entirely "
            "on my local computer."
        ),
        (
            "Silence timeout",
            "Remain silent for ten seconds."
        ),
    ]

    for index, (name, instruction) in enumerate(tests, 1):

        print(f"\n=== TEST {index}: {name} ===")
        print(instruction)

        input("Press Enter when ready...")

        audio = listener.listen()

        print("\n=== LISTENING METRICS ===")

        for key, value in listener.last_metrics.items():

            if isinstance(value, float):
                print(f"{key}: {value:.4f}")
            else:
                print(f"{key}: {value}")

        if audio.size == 0:

            print("No audio captured.")

            if index == 3:
                print(
                    "Silence test:",
                    "PASSED"
                    if listener.last_metrics.get("stop_reason")
                    == "no_speech_timeout"
                    else "FAILED"
                )
            else:
                print("Speech test: FAILED")

            continue

        start = perf_counter()

        text = recognition.transcribe(audio)

        print("\nTranscription:", text)
        print(
            f"Recognition time: "
            f"{perf_counter()-start:.3f}s"
        )

        if index == 3:
            print("Silence test: FAILED - audio detected.")
        else:
            print(
                "Speech captured:",
                "YES" if text else "NO"
            )
            print("Verify transcription accuracy manually.")

    print("\n=== DIAGNOSTIC COMPLETE ===")


if __name__ == "__main__":
    main()
