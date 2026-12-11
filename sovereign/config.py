from dataclasses import dataclass
from os import environ
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True, slots=True)
class Settings:
    name: str = "SOVEREIGN"
    version: str = "0.1.0-dev"
    developer: str = "HR-Presents"

    # Local intelligence
    ollama_url: str = "http://127.0.0.1:11434"
    llm_model: str = "qwen3.5:2b"
    llm_context: int = 2048
    llm_temperature: float = 0.3
    llm_max_tokens: int = 128
    llm_timeout: int = 120

    # Speech recognition
    whisper_model: str = "base"
    whisper_device: str = "cpu"
    whisper_precision: str = "int8"
    whisper_threads: int = 4
    whisper_directory: Path = ROOT / "models" / "whisper"

    # Audio
    recognition_rate: int = 16000
    recording_seconds: int = 7

    # Speech synthesis
    voice_model: Path = ROOT / "models" / "kokoro" / "kokoro-v1.0.onnx"
    voice_library: Path = ROOT / "models" / "kokoro" / "voices-v1.0.bin"
    voice_name: str = "bm_george"
    voice_language: str = "en-gb"
    voice_speed: float = 1.0

    # Local storage
    data_directory: Path = ROOT / "data"
    log_directory: Path = ROOT / "logs"


def load_settings():
    development_state = environ.get("SOVEREIGN_DEV_STATE_DIR")
    if not development_state:
        return Settings()
    root = Path(development_state)
    if not root.is_absolute():
        raise ValueError("SOVEREIGN_DEV_STATE_DIR must be an absolute path.")
    return Settings(data_directory=root / "data", log_directory=root / "logs")


settings = load_settings()
