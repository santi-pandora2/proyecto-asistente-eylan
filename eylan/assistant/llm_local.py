from __future__ import annotations

import requests


class LocalLLM:
    def __init__(self, model: str, base_url: str) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")

    def generate(self, prompt: str, system: str = "") -> str:
        # Try Ollama python client first, fallback to HTTP API.
        try:
            import ollama  # type: ignore

            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})
            res = ollama.chat(model=self.model, messages=messages)
            return (res.get("message", {}) or {}).get("content", "").strip() or "Sin respuesta del modelo, señor."
        except Exception:
            pass

        try:
            payload = {
                "model": self.model,
                "prompt": f"{system}\n\nUsuario: {prompt}\nEylan:" if system else prompt,
                "stream": False,
            }
            r = requests.post(f"{self.base_url}/api/generate", json=payload, timeout=60)
            r.raise_for_status()
            data = r.json()
            return (data.get("response") or "").strip() or "Sin respuesta del modelo, señor."
        except Exception as e:
            return (
                "No pude contactar el modelo local, señor. "
                "Verifique que Ollama esté ejecutándose (ejecute `ollama serve`) "
                f"y que el modelo '{self.model}' esté disponible (`ollama pull {self.model}`). "
                f"Detalle: {e}"
            )
