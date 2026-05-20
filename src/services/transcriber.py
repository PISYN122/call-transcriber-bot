from pathlib import Path


class Transcriber:
    def __init__(self, provider: str, openai_api_key: str, openai_model: str, local_model: str):
        self.provider = provider
        self.openai_api_key = openai_api_key
        self.openai_model = openai_model
        self.local_model = local_model
        self._local_whisper_model = None

    def transcribe(self, audio_path: Path) -> str:
        if self.provider == "openai":
            return self._transcribe_openai(audio_path)
        if self.provider == "local":
            return self._transcribe_local(audio_path)
        raise ValueError(f"Unknown TRANSCRIBE_PROVIDER={self.provider}. Use openai або local.")

    def _transcribe_openai(self, audio_path: Path) -> str:
        if not self.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is empty. Set it in .env or use TRANSCRIBE_PROVIDER=local.")

        from openai import OpenAI
        client = OpenAI(api_key=self.openai_api_key)
        with audio_path.open("rb") as f:
            result = client.audio.transcriptions.create(
                model=self.openai_model,
                file=f,
                language="uk",
            )

        return getattr(result, "text", str(result)).strip()

    def _transcribe_local(self, audio_path: Path) -> str:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "faster-whisper is not installed. Run: pip install -r requirements-local-whisper.txt"
            ) from exc

        if self._local_whisper_model is None:
            self._local_whisper_model = WhisperModel(self.local_model, device="cpu", compute_type="int8")

        segments, _info = self._local_whisper_model.transcribe(
            str(audio_path),
            language="uk",
            vad_filter=True,
        )
        return "\n".join(segment.text.strip() for segment in segments if segment.text.strip()).strip()
