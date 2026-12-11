from time import perf_counter

import numpy as np

from sovereign.audio.listener import DynamicListener
from sovereign.audio.recognition import SpeechRecognition


PROMPT = (
    "SOVEREIGN, HR-Presents, artificial intelligence, "
    "Windows, Notepad, PowerShell, Python, "
    "computer, browser, local assistant."
)


def normalize(audio):

    peak = float(np.max(np.abs(audio)))

    if peak < 0.000001:
        return audio.copy()

    gain = min(0.8 / peak, 8.0)

    return np.clip(
        audio * gain, -1.0, 1.0
    ).astype(np.float32)


def main():

    print("=" * 60)
    print("SOVEREIGN - RECOGNITION BENCHMARK")
    print("=" * 60)

    listener = DynamicListener()
    recognition = SpeechRecognition()

    configurations = [
        ("A - Current baseline", False, 1, None, True),
        ("B - Normalized audio", True, 1, None, True),
        ("C - Vocabulary prompt", False, 1, PROMPT, True),
        ("D - Beam search", False, 3, None, True),
        ("E - Combined optimized", True, 3, PROMPT, False),
        ("F - Combined fast", True, 1, PROMPT, False),
    ]

    sentences = [
        "Hello Sovereign.",
        "Sovereign is my personal artificial intelligence assistant.",
        "Open Notepad and write a Python program.",
    ]

    for index, sentence in enumerate(sentences, 1):

        print(f"\n=== SPEECH SAMPLE {index} ===")
        print(f"Say: {sentence}")

        input("Press Enter when ready...")

        audio = listener.listen()

        if audio.size == 0:
            print("No speech captured.")
            continue

        normalized = normalize(audio)

        print("\n=== AUDIO METRICS ===")
        print(f"Duration: {audio.size / 16000:.3f}s")
        print(f"Peak: {np.max(np.abs(audio)):.6f}")
        print(f"RMS: {np.sqrt(np.mean(audio**2)):.6f}")
        print(
            f"Normalized peak: "
            f"{np.max(np.abs(normalized)):.6f}"
        )

        for name, norm, beam, prompt, vad in configurations:

            source = normalized if norm else audio

            start = perf_counter()

            segments, _ = recognition.model.transcribe(
                source,
                language="en",
                beam_size=beam,
                initial_prompt=prompt,
                vad_filter=vad,
                condition_on_previous_text=False,
            )

            text = " ".join(
                segment.text.strip()
                for segment in segments
            ).strip()

            elapsed = perf_counter() - start

            print(f"\n{name}")
            print(f"Text: {text}")
            print(f"Latency: {elapsed:.3f}s")

    print("\n=== BENCHMARK COMPLETE ===")


if __name__ == "__main__":
    main()
