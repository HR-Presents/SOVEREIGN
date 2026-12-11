import os

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

import numpy as np

from faster_whisper import WhisperModel
from sovereign.config import settings


class SpeechRecognition:

    VOCABULARY = (
        "SOVEREIGN, HR-Presents, artificial intelligence, "
        "Windows, Notepad, PowerShell, Python, "
        "computer, browser, local assistant."
    )

    def __init__(self):

        self.model = WhisperModel(
            settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_precision,
            cpu_threads=settings.whisper_threads,
            download_root=str(settings.whisper_directory),
            local_files_only=True,
        )

    @staticmethod
    def normalize(audio):

        audio = np.asarray(
            audio, dtype=np.float32
        ).reshape(-1)

        if audio.size == 0:
            return audio

        peak = float(np.max(np.abs(audio)))

        if peak < 0.000001:
            return audio

        gain = min(0.8 / peak, 8.0)

        return np.clip(
            audio * gain,
            -1.0,
            1.0,
        ).astype(np.float32)

    def transcribe(self, audio):

        audio = self.normalize(audio)

        if audio.size == 0:
            return ""

        segments, _ = self.model.transcribe(
            audio,
            language="en",
            beam_size=3,
            initial_prompt=self.VOCABULARY,
            vad_filter=False,
            condition_on_previous_text=False,
        )

        return " ".join(
            segment.text.strip()
            for segment in segments
        ).strip()
