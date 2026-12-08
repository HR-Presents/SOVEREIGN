import os

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

from faster_whisper import WhisperModel

from sovereign.config import settings


class SpeechRecognition:

    def __init__(self):

        self.model = WhisperModel(
            settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_precision,
            cpu_threads=settings.whisper_threads,
            download_root=str(settings.whisper_directory),
            local_files_only=True,
        )

    def transcribe(self, audio):

        if audio.size == 0:
            return ""

        segments, _ = self.model.transcribe(
            audio,
            language="en",
            beam_size=1,
            vad_filter=True,
            condition_on_previous_text=False,
        )

        return " ".join(
            segment.text.strip()
            for segment in segments
        ).strip()
