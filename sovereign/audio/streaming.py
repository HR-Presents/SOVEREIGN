
import re

from queue import Queue, Empty, Full
from threading import Thread, Event
from time import perf_counter

import sounddevice as sd


class SentenceBuffer:

    MAX_CHARS = 240

    ABBREVIATIONS = {
        "mr.", "mrs.", "ms.", "dr.", "prof.",
        "e.g.", "i.e.", "etc.", "vs.", "no."
    }

    def __init__(self):
        self.pending = ""

    def feed(self, text):

        self.pending += text
        ready = []

        while self.pending:

            boundary = None

            for match in re.finditer(
                r"[.!?]+[\"']?\s+|\n+",
                self.pending
            ):

                candidate = self.pending[:match.end()].strip()

                last = candidate.split()[-1].casefold() if candidate else ""

                if last in self.ABBREVIATIONS:
                    continue

                if len(candidate) < 12:
                    continue

                boundary = match.end()
                break

            if boundary is None:

                if len(self.pending) <= self.MAX_CHARS:
                    break

                boundary = self.pending.rfind(
                    " ", 0, self.MAX_CHARS
                )

                if boundary <= 0:
                    boundary = self.MAX_CHARS

            sentence = self.pending[:boundary].strip()
            self.pending = self.pending[boundary:].lstrip()

            if sentence:
                ready.append(sentence)

        return ready

    def flush(self):

        remaining = self.pending.strip()
        self.pending = ""

        return [remaining] if remaining else []


class StreamingVoice:

    def __init__(self, synthesis, *, should_stop=None, on_playback=None):

        self.synthesis = synthesis
        self.should_stop = should_stop
        self.on_playback = on_playback

        self.queue = Queue(maxsize=4)
        self.cancelled = Event()
        self.finished = Event()

        self.error = None

        self.started = None
        self.first_audio = None
        self.synthesis_seconds = 0.0
        self.audio_seconds = 0.0
        self.segments = 0

        self.worker = None

    def start(self):

        if self.worker is not None:
            raise RuntimeError("Voice pipeline already started.")

        self.started = perf_counter()

        self.worker = Thread(
            target=self._run,
            name="sovereign-voice",
            daemon=False
        )

        self.worker.start()

    def submit(self, text):

        if self.worker is None:
            raise RuntimeError("Voice pipeline not started.")

        if self.finished.is_set():
            raise RuntimeError("Voice pipeline already finished.")

        if not text.strip():
            return

        while not self.stopping():

            if self.error is not None:
                raise RuntimeError(
                    "Voice worker failed."
                ) from self.error

            try:
                self.queue.put(text, timeout=0.1)
                return

            except Full:
                continue

        raise RuntimeError("Voice pipeline cancelled.")

    def stopping(self):
        return self.cancelled.is_set() or (
            self.should_stop is not None and self.should_stop()
        )

    def _run(self):

        try:

            while not self.stopping():

                try:
                    text = self.queue.get(timeout=0.1)

                except Empty:

                    if self.finished.is_set():
                        break

                    continue

                if self.stopping():
                    break

                started = perf_counter()

                samples, rate = self.synthesis.generate(text)

                self.synthesis_seconds += (
                    perf_counter() - started
                )

                if self.stopping():
                    break

                if samples is None or len(samples) == 0:
                    continue

                if rate <= 0:
                    raise ValueError("Invalid audio sample rate.")

                if self.first_audio is None:
                    self.first_audio = (
                        perf_counter() - self.started
                    )

                with sd.OutputStream(
                    samplerate=rate,
                    channels=1,
                    dtype="float32"
                ) as stream:

                    import numpy as np

                    audio = np.asarray(
                        samples,
                        dtype=np.float32
                    ).reshape(-1, 1)

                    block_size = max(1, int(rate * 0.05))
                    if self.on_playback is not None and not self.stopping():
                        self.on_playback()

                    for offset in range(
                        0, len(audio), block_size
                    ):

                        if self.stopping():
                            stream.abort()
                            break

                        stream.write(
                            audio[offset:offset + block_size]
                        )

                if not self.stopping():

                    self.audio_seconds += len(samples) / rate
                    self.segments += 1

        except Exception as error:

            self.error = error
            self.cancelled.set()

    def finish(self):

        self.finished.set()

        while self.worker.is_alive():
            self.worker.join(timeout=0.1)

        if self.error is not None:
            raise RuntimeError(
                "Voice worker failed."
            ) from self.error

        return self.metrics()

    def cancel(self):

        self.cancelled.set()
        self.finished.set()

        if self.worker is not None:

            while self.worker.is_alive():
                self.worker.join(timeout=0.1)

    def metrics(self):

        return {
            "first_audio": self.first_audio,
            "synthesis_seconds": self.synthesis_seconds,
            "audio_seconds": self.audio_seconds,
            "segments": self.segments,
            "total_seconds": (
                perf_counter() - self.started
                if self.started is not None else 0.0
            )
        }
