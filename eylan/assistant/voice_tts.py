from __future__ import annotations

import asyncio
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional


class TextToSpeech:
    """Motor de voz de Eylan.

    Motores:
      - auto:    Windows intenta SAPI con la voz que coincida (por defecto "Leonor");
                 si no la encuentra, usa Edge TTS. En Linux/macOS usa Edge TTS.
      - edge:    Edge TTS (requiere internet). Voz española configurable.
      - sapi:    SAPI5 de Windows (pyttsx3). Busca la voz que coincida con `sapi_match`.
      - command: ejecuta un comando externo configurable que genere un audio.
                 Plantilla con {text} y {out}. Ejemplo:
                 mi_tts --text "{text}" --out "{out}"
    """

    def __init__(
        self,
        engine: str = "auto",
        voice: str = "es-ES-ElviraNeural",
        sapi_match: str = "Leonor",
        rate: int = 175,
        command_template: str = "",
    ) -> None:
        self.engine = (engine or "auto").strip().lower()
        self.voice = voice
        self.sapi_match = sapi_match
        self.rate = rate
        self.command_template = command_template

    # ------------------------------------------------------------------ API
    def describe(self) -> str:
        if self.engine == "command":
            return "Comando externo"
        if self.engine == "sapi" or (self.engine == "auto" and sys.platform.startswith("win")):
            v = self._find_sapi_voice()
            if v:
                return f"SAPI: {v}"
            if self.engine == "sapi":
                return "SAPI (no se encontró la voz; se usará Edge)"
        if self._edge_available():
            return f"Edge TTS: {self.voice}"
        return "pyttsx3 local (Edge TTS no instalado)"

    @staticmethod
    def _edge_available() -> bool:
        try:
            import edge_tts  # type: ignore  # noqa: F401

            return True
        except Exception:
            return False

    def speak(self, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        # No bloquear la interfaz.
        threading.Thread(target=self._speak_blocking, args=(text,), daemon=True).start()

    def speak_blocking(self, text: str) -> None:
        text = (text or "").strip()
        if text:
            self._speak_blocking(text)

    # ------------------------------------------------------------- internos
    def _speak_blocking(self, text: str) -> None:
        if self.engine == "command":
            if self._speak_command(text):
                return
            self._speak_edge(text)
            return

        if self.engine == "sapi":
            if self._speak_sapi(text):
                return
            self._speak_edge(text)
            return

        if self.engine == "auto" and sys.platform.startswith("win"):
            if self._speak_sapi(text):
                return

        if self._speak_edge(text):
            return

        # Último recurso: pyttsx3 local (espeak/otro).
        self._speak_pyttsx3(text)

    # --------------------------------------------------------------- Edge TTS
    def _speak_edge(self, text: str) -> bool:
        try:
            asyncio.run(self._speak_edge_async(text))
            return True
        except Exception:
            return False

    async def _speak_edge_async(self, text: str) -> None:
        import edge_tts  # type: ignore

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            tmp = Path(f.name)
        try:
            communicate = edge_tts.Communicate(text, self.voice)
            await communicate.save(str(tmp))
            self._play(tmp)
        finally:
            # En Windows os.startfile es asíncrono: damos margen antes de borrar.
            self._cleanup(tmp, 120 if sys.platform.startswith("win") else 0)

    # ----------------------------------------------------------------- SAPI
    def _find_sapi_voice(self) -> Optional[str]:
        if not sys.platform.startswith("win"):
            return None
        try:
            import pyttsx3  # type: ignore

            eng = pyttsx3.init("sapi5")
            match = (self.sapi_match or "").lower()
            for v in eng.getProperty("voices") or []:
                name = f"{getattr(v, 'name', '')} {getattr(v, 'id', '')}".lower()
                if match and match in name:
                    return getattr(v, "name", None) or getattr(v, "id", None)
            return None
        except Exception:
            return None

    def _speak_sapi(self, text: str) -> bool:
        if not sys.platform.startswith("win"):
            return False
        try:
            import pyttsx3  # type: ignore

            eng = pyttsx3.init("sapi5")
            match = (self.sapi_match or "").lower()
            chosen = None
            for v in eng.getProperty("voices") or []:
                name = f"{getattr(v, 'name', '')} {getattr(v, 'id', '')}".lower()
                if match and match in name:
                    chosen = v
                    break
            if chosen is None:
                return False
            eng.setProperty("voice", chosen.id)
            eng.setProperty("rate", self.rate)
            eng.say(text)
            eng.runAndWait()
            return True
        except Exception:
            return False

    # -------------------------------------------------------------- pyttsx3
    def _speak_pyttsx3(self, text: str) -> bool:
        try:
            import pyttsx3  # type: ignore

            eng = pyttsx3.init()
            eng.setProperty("rate", self.rate)
            eng.say(text)
            eng.runAndWait()
            return True
        except Exception:
            return False

    # --------------------------------------------------------------- Comando
    def _speak_command(self, text: str) -> bool:
        template = (self.command_template or "").strip()
        if not template:
            return False
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            out = Path(f.name)
        try:
            cmd = template.replace("{text}", text).replace("{out}", str(out))
            if sys.platform.startswith("win"):
                subprocess.run(cmd, shell=True, check=False)
            else:
                subprocess.run(shlex.split(cmd), check=False)
            if out.exists() and out.stat().st_size > 0:
                self._play(out)
                return True
            return False
        except Exception:
            return False
        finally:
            self._cleanup(out, 120 if sys.platform.startswith("win") else 0)

    @staticmethod
    def _cleanup(path: Path, delay: int = 0) -> None:
        def _remove() -> None:
            try:
                path.unlink()
            except Exception:
                pass

        if delay > 0:
            threading.Timer(delay, _remove).start()
        else:
            _remove()

    # --------------------------------------------------------------- Reproducir
    def _play(self, path: Path) -> None:
        if sys.platform.startswith("win"):
            if self._play_miniaudio(path):
                return
            try:
                os.startfile(str(path))  # type: ignore[attr-defined]
            except Exception:
                pass
            return

        candidates = []
        if sys.platform == "darwin":
            candidates.append(["afplay", str(path)])
        candidates += [
            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(path)],
            ["mpv", "--no-video", "--really-quiet", str(path)],
            ["mpg123", "-q", str(path)],
            ["paplay", str(path)],
            ["aplay", "-q", str(path)],
        ]
        for cmd in candidates:
            if shutil.which(cmd[0]):
                subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return

        # Último recurso multiplataforma: miniaudio (incluido en requirements).
        self._play_miniaudio(path)

    @staticmethod
    def _play_miniaudio(path: Path) -> bool:
        try:
            import miniaudio  # type: ignore

            info = miniaudio.get_file_info(str(path))
            stream = miniaudio.stream_file(str(path))
            with miniaudio.PlaybackDevice() as device:
                device.start(stream)
                # start() reproduce en segundo plano; esperamos la duración del audio.
                time.sleep(max(0.5, float(info.duration) + 0.25))
            return True
        except Exception:
            return False
