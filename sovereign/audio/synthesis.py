import sounddevice as sd

from kokoro_onnx import Kokoro

from sovereign.config import settings


class SpeechSynthesis:

    def __init__(self):

        self.model = Kokoro(
            str(settings.voice_model),
            str(settings.voice_library),
        )

    def generate(self, text):

        text = text.strip()

        if not text:
            return None, None

        return self.model.create(
            text,
            voice=settings.voice_name,
            speed=settings.voice_speed,
            lang=settings.voice_language,
        )

    def speak(self, text):

        samples, rate = self.generate(text)

        if samples is None:
            return

        sd.play(samples, rate)
        sd.wait()

    def stop(self):
        sd.stop()
