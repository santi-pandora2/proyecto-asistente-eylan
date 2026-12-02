from __future__ import annotations

import tempfile
import time
import wave
from pathlib import Path
from typing import Optional


class SpeechToText:
    """Captura de voz y transcripción local.

    Usa miniaudio (incluido en requirements, sin PortAudio) y, si falla,
    intenta sounddevice como alternativa. La transcripción usa faster-whisper.
    """

    def __init__(self, model_size: str = "small") -> None:
        self.model_size = model_size
        self._model = None

    def listen_once(self, seconds: int = 5, samplerate: int = 16000) -> str:
        pcm = self._record_miniaudio(seconds, samplerate)
        if pcm is None:
            pcm = self._record_sounddevice(seconds, samplerate)
        if pcm is None:
            raise RuntimeError(
                "No se pudo acceder al micrófono. Verifique que haya un dispositivo de entrada "
                "y que el sistema tenga ALSA/PulseAudio."
            )
        return self._transcribe(pcm, samplerate)

    def _ensure_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel  # type: ignore

            self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
        return self._model

    def _record_miniaudio(self, seconds: int, samplerate: int) -> Optional[bytes]:
        try:
            import miniaudio  # type: ignore

            frames = []

            def callback():
                while True:
                    samples = yield
                    frames.append(samples)

            gen = callback()
            next(gen)
            try:
                with miniaudio.CaptureDevice(
                    input_format=miniaudio.SampleFormat.SIGNED16,
                    nchannels=1,
                    sample_rate=samplerate,
                    buffersize_msec=50,
                ) as device:
                    device.start(gen)
                    time.sleep(seconds)
                    device.stop()
            except Exception:
                # Fallback: dispositivo por defecto del sistema
                with miniaudio.CaptureDevice(
                    input_format=miniaudio.SampleFormat.SIGNED16,
                    nchannels=1,
                    sample_rate=samplerate,
                ) as device:
                    device.start(gen)
                    time.sleep(seconds)
                    device.stop()

            if not frames:
                return None
            return b"".join(frame.tobytes() for frame in frames)
        except Exception:
            return None

    def _record_sounddevice(self, seconds: int, samplerate: int) -> Optional[bytes]:
        try:
            import sounddevice as sd  # type: ignore

            audio = sd.rec(int(seconds * samplerate), samplerate=samplerate, channels=1, dtype="int16")
            sd.wait()
            return audio.tobytes()
        except Exception:
            return None

    def _transcribe(self, pcm: bytes, samplerate: int) -> str:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tmp = Path(f.name)
        try:
            with wave.open(str(tmp), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(samplerate)
                wf.writeframes(pcm)
            model = self._ensure_model()
            segments, info = model.transcribe(
                str(tmp),
                language="es",
                beam_size=5,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500},
            )
            text = " ".join(s.text.strip() for s in segments).strip()
            # Evitar falsos positivos comunes de whisper en silencio.
            hallucinations = {
                "gracias por ver el video", "gracias por ver el vídeo",
                "suscribete", "suscríbete", "subtítulos", "subtitulos",
            }
            norm = " ".join(text.lower().split())
            if norm in hallucinations:
                return ""
            return text
        finally:
            try:
                tmp.unlink()
            except Exception:
                pass
