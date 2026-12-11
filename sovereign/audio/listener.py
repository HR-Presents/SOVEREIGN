from collections import deque
from time import perf_counter

import av
import numpy as np
import sounddevice as sd

from sovereign.audio.vad import StreamingVAD


class DynamicListener:

    SAMPLE_RATE = 16000
    FRAME_SIZE = 512

    SPEECH_THRESHOLD = 0.50
    SILENCE_THRESHOLD = 0.35

    START_FRAMES = 3
    SILENCE_FRAMES = 20
    PRE_ROLL_FRAMES = 10

    WAIT_TIMEOUT = 10.0
    MAX_UTTERANCE = 30.0

    def __init__(self):
        self.vad = StreamingVAD()
        self.last_metrics = {}

    def listen(self, *, should_stop=None, on_amplitude=None):

        self.vad.reset()
        self.last_metrics = {}

        device = sd.query_devices(kind="input")
        rate = int(device["default_samplerate"])

        block_size = max(1, round(rate * 0.032))

        resampler = av.AudioResampler(
            format="fltp",
            layout="mono",
            rate=self.SAMPLE_RATE,
        )

        pending = np.empty(0, dtype=np.float32)

        pre_roll = deque(
            maxlen=self.PRE_ROLL_FRAMES
        )

        recorded = []

        active = False
        speech_frames = 0
        silence_frames = 0
        frames_processed = 0
        peak_probability = 0.0
        speech_started = None

        reason = "unknown"
        finished = False

        started = perf_counter()
        last_amplitude = started

        print("[LISTENER] Waiting for speech...", flush=True)

        with sd.InputStream(
            samplerate=rate,
            channels=1,
            dtype="float32",
            blocksize=block_size,
        ) as stream:

            while not finished:

                now = perf_counter()
                if should_stop is not None and should_stop():
                    reason = "cancelled"
                    recorded.clear()
                    break

                if not active:
                    if now - started >= self.WAIT_TIMEOUT:
                        reason = "no_speech_timeout"
                        break

                elif now - speech_started >= self.MAX_UTTERANCE:
                    reason = "maximum_duration"
                    break

                samples, overflow = stream.read(block_size)

                if overflow:
                    raise RuntimeError(
                        "Microphone input overflow."
                    )

                if on_amplitude is not None and now - last_amplitude >= 0.1:
                    peak = float(np.max(np.abs(samples)))
                    if np.isfinite(peak):
                        on_amplitude(min(1.0, peak))
                    last_amplitude = now

                audio = np.ascontiguousarray(
                    samples.reshape(1, -1)
                )

                frame = av.AudioFrame.from_ndarray(
                    audio,
                    format="fltp",
                    layout="mono",
                )

                frame.sample_rate = rate

                for converted in resampler.resample(frame):

                    pending = np.concatenate([
                        pending,
                        converted.to_ndarray().flatten(),
                    ])

                while pending.size >= self.FRAME_SIZE:

                    chunk = pending[
                        :self.FRAME_SIZE
                    ].copy()

                    pending = pending[self.FRAME_SIZE:]

                    probability = self.vad.probability(chunk)

                    frames_processed += 1

                    peak_probability = max(
                        peak_probability,
                        probability,
                    )

                    if not active:

                        pre_roll.append(chunk)

                        if probability >= self.SPEECH_THRESHOLD:
                            speech_frames += 1
                        else:
                            speech_frames = 0

                        if speech_frames >= self.START_FRAMES:

                            active = True
                            speech_started = perf_counter()

                            recorded.extend(pre_roll)
                            pre_roll.clear()

                            print(
                                "[LISTENER] Speech detected.",
                                flush=True,
                            )

                    else:

                        recorded.append(chunk)

                        if probability < self.SILENCE_THRESHOLD:
                            silence_frames += 1
                        else:
                            silence_frames = 0

                        if silence_frames >= self.SILENCE_FRAMES:

                            reason = "end_of_speech"
                            finished = True

                            print(
                                "[LISTENER] End of speech.",
                                flush=True,
                            )

                            break

        elapsed = perf_counter() - started

        if recorded:
            result = np.concatenate(recorded).astype(
                np.float32
            )
        else:
            result = np.empty(0, dtype=np.float32)

        self.last_metrics = {
            "input_rate": rate,
            "frames_processed": frames_processed,
            "peak_probability": peak_probability,
            "listening_time": elapsed,
            "audio_duration": result.size / self.SAMPLE_RATE,
            "stop_reason": reason,
        }

        return result
