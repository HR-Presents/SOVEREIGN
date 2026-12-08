from dataclasses import dataclass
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


settings = Settings()
