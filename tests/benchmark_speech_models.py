import re
import gc
from pathlib import Path
from time import perf_counter
from statistics import mean, median

import numpy as np
from faster_whisper import WhisperModel

from sovereign.audio.listener import DynamicListener


MODEL_DIRECTORY = Path.cwd() / "models" / "whisper"

PROMPT = (
    "SOVEREIGN, HR-Presents, artificial intelligence, "
    "Windows, Notepad, PowerShell, Python, "
    "computer, browser, local assistant."
)

SENTENCES = [
    "Hello Sovereign.",
    "How are you doing today?",
    "Sovereign is my personal artificial intelligence assistant.",
    "Open Notepad and write a Python program.",
    "Search the internet for the latest technology news.",
    "Open PowerShell and show my computer information.",
    "Stop the current operation immediately.",
    "Do not delete any files without my permission.",
]


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def word_errors(reference, hypothesis):

    ref = words(reference)
    hyp = words(hypothesis)

    previous = list(range(len(hyp) + 1))

    for i, expected in enumerate(ref, 1):

        current = [i]

        for j, actual in enumerate(hyp, 1):

            current.append(min(
                current[j - 1] + 1,
                previous[j] + 1,
                previous[j - 1] + (expected != actual),
            ))

        previous = current

    return previous[-1], len(ref)


def normalize(audio):

    peak = float(np.max(np.abs(audio)))

    if peak < 0.000001:
        return audio.copy()

    gain = min(0.8 / peak, 8.0)

    return np.clip(
        audio * gain, -1.0, 1.0
    ).astype(np.float32)


def transcribe(model, audio):

    segments, _ = model.transcribe(
        audio,
        language="en",
        beam_size=3,
        initial_prompt=PROMPT,
        vad_filter=False,
        condition_on_previous_text=False,
    )

    return " ".join(
        segment.text.strip()
        for segment in segments
    ).strip()


def main():

    print("=" * 60)
    print("SOVEREIGN - SPEECH MODEL COMPARISON")
    print("=" * 60)

    listener = DynamicListener()

    recordings = []

    print("\n=== AUDIO ACQUISITION ===")
    print("All recordings remain in RAM.")
    print("Read each sentence exactly as displayed.")

    for index, sentence in enumerate(SENTENCES, 1):

        while True:

            print(f"\nSample {index}/{len(SENTENCES)}")
            print(f"Say: {sentence}")

            input("Press Enter when ready...")

            audio = listener.listen()

            if audio.size == 0:
                print("No speech detected. Try again.")
                continue

            print(
                f"Captured: {audio.size / 16000:.3f}s"
            )

            confirmation = input(
                "Did you read the exact sentence? [y/n]: "
            ).strip().lower()

            if confirmation != "y":
                print("Repeating sample.")
                continue

            recordings.append(
                (sentence, normalize(audio))
            )

            break

    results = {}

    for name in ["base", "small"]:

        print(f"\n{'=' * 60}")
        print(f"MODEL: WHISPER {name.upper()}")
        print("=" * 60)

        start = perf_counter()

        model = WhisperModel(
            name,
            device="cpu",
            compute_type="int8",
            cpu_threads=4,
            download_root=str(MODEL_DIRECTORY),
            local_files_only=True,
        )

        load_time = perf_counter() - start

        print(f"Load time: {load_time:.3f}s")

        print("Warming up model...")

        transcribe(model, recordings[0][1])

        latencies = []
        errors = 0
        total_words = 0
        exact_matches = 0

        for index, (reference, audio) in enumerate(
            recordings, 1
        ):

            start = perf_counter()

            hypothesis = transcribe(model, audio)

            latency = perf_counter() - start

            edits, count = word_errors(
                reference, hypothesis
            )

            errors += edits
            total_words += count
            latencies.append(latency)

            if edits == 0:
                exact_matches += 1

            print(f"\nSample {index}")
            print(f"Expected: {reference}")
            print(f"Actual:   {hypothesis}")
            print(f"Word errors: {edits}/{count}")
            print(f"Latency: {latency:.3f}s")

        results[name] = {
            "load_time": load_time,
            "mean_latency": mean(latencies),
            "median_latency": median(latencies),
            "max_latency": max(latencies),
            "wer": errors / total_words * 100,
            "exact_matches": exact_matches,
            "samples": len(recordings),
        }

        del model
        gc.collect()

    print("\n" + "=" * 60)
    print("FINAL MODEL COMPARISON")
    print("=" * 60)

    for name, result in results.items():

        print(f"\nWHISPER {name.upper()}")

        print(
            f"Word error rate: "
            f"{result['wer']:.2f}%"
        )

        print(
            f"Exact matches: "
            f"{result['exact_matches']}/"
            f"{result['samples']}"
        )

        print(
            f"Average latency: "
            f"{result['mean_latency']:.3f}s"
        )

        print(
            f"Median latency: "
            f"{result['median_latency']:.3f}s"
        )

        print(
            f"Maximum latency: "
            f"{result['max_latency']:.3f}s"
        )

        print(
            f"Initialization: "
            f"{result['load_time']:.3f}s"
        )

    print("\n=== BENCHMARK COMPLETE ===")


if __name__ == "__main__":
    main()
