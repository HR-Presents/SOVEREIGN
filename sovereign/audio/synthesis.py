
import sounddevice as sd
import onnxruntime as ort

from kokoro_onnx import Kokoro
from sovereign.config import settings


class SpeechSynthesis:

    def __init__(self):

        options = ort.SessionOptions()

        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1

        options.execution_mode = (
            ort.ExecutionMode.ORT_SEQUENTIAL
        )

        options.graph_optimization_level = (
            ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        )

        options.add_session_config_entry(
            "session.intra_op.allow_spinning", "0"
        )

        options.add_session_config_entry(
            "session.inter_op.allow_spinning", "0"
        )

        self.session = ort.InferenceSession(
            str(settings.voice_model),
            sess_options=options,
            providers=["CPUExecutionProvider"]
        )

        self.model = Kokoro.from_session(
            self.session,
            str(settings.voice_library)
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
