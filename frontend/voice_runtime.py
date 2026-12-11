"""Local adapters for the official speech services."""
import importlib.util
import io
import wave
from threading import Lock

from sovereign.config import settings

SPEECH_LOCK = Lock()
recognizer = None
synthesizer = None


def capabilities():
    return {
        "input": settings.whisper_directory.is_dir()
        and all(importlib.util.find_spec(name) is not None for name in ("faster_whisper", "numpy")),
        "output": settings.voice_model.is_file() and settings.voice_library.is_file()
        and all(importlib.util.find_spec(name) is not None for name in ("kokoro_onnx", "onnxruntime", "sounddevice")),
    }


def transcribe(raw):
    global recognizer
    import numpy as np
    from sovereign.audio.recognition import SpeechRecognition
    from sovereign.audio.vad import StreamingVAD

    vad = StreamingVAD()
    audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    size = vad.FRAME_SIZE
    voiced = 0
    for start in range(0, len(audio) - size + 1, size):
        if vad.probability(audio[start:start + size]) >= 0.5:
            voiced += 1
            if voiced >= 3:
                break
    if voiced < 3:
        return ""
    if recognizer is None:
        recognizer = SpeechRecognition()
    return recognizer.transcribe(audio)


def synthesize(text):
    global synthesizer
    import numpy as np
    from sovereign.audio.synthesis import SpeechSynthesis

    if synthesizer is None:
        synthesizer = SpeechSynthesis()
    samples, rate = synthesizer.generate(text)
    if samples is None or not rate:
        raise ValueError("No speech generated.")
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return output.getvalue()
