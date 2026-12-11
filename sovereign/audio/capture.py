import av
import numpy as np
import sounddevice as sd

from sovereign.config import settings


class AudioCapture:

    def record(self, duration=None):
        duration = duration or settings.recording_seconds

        device = sd.query_devices(kind="input")
        rate = int(device["default_samplerate"])

        audio = sd.rec(
            int(duration * rate),
            samplerate=rate,
            channels=1,
            dtype="float32",
        )

        sd.wait()

        audio = np.ascontiguousarray(
            audio.reshape(1, -1)
        )

        peak = float(np.max(np.abs(audio)))

        if peak < 0.001:
            return np.array([], dtype=np.float32)

        if peak < 0.5:
            audio *= min(0.8 / peak, 4.0)

        frame = av.AudioFrame.from_ndarray(
            audio,
            format="fltp",
            layout="mono",
        )

        frame.sample_rate = rate

        resampler = av.AudioResampler(
            format="fltp",
            layout="mono",
            rate=settings.recognition_rate,
        )

        frames = resampler.resample(frame)
        frames += resampler.resample(None)

        if not frames:
            return np.array([], dtype=np.float32)

        return np.concatenate([
            frame.to_ndarray().flatten()
            for frame in frames
        ]).astype(np.float32)
