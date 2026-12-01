from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from config.settings import Settings
from modules.activities import ActivityRequest, generate_activity
from modules.education_news import get_education_news, search_news
from modules.gmail_client import GmailClient, MailItem
from modules.web_search import search_web, format_results
from .llm_local import LocalLLM


@dataclass
class AssistantResponse:
    text: str
    mails: list[MailItem] = field(default_factory=list)
    speak: bool = True


class EylanAssistant:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.llm = LocalLLM(settings.ollama_model, settings.ollama_url)
        self.gmail = GmailClient(settings.gmail_imap_host, settings.gmail_imap_port)
        self.pending_action: Optional[str] = None  # gmail_connect | gmail_fetch
        self.pending_email: Optional[str] = None

    def greet(self) -> str:
        return f"Buenas, {self.settings.user_title}. Soy Eylan, su asistente. ¿En qué puedo ayudarle?"

    def handle(self, text: str) -> AssistantResponse:
        raw = (text or "").strip()
        if not raw:
            return AssistantResponse(f"Lo escucho, {self.settings.user_title}.", speak=False)

        low = raw.lower()

        # Handle pending confirmations first.
        if self.pending_action:
            return self._handle_pending(low, raw)

        if "noticia" in low or "noticias" in low:
            q = raw
            # Si el usuario pide noticias de un tema, úsalo como consulta.
            m = re.search(r"noticias?\s+(?:de|sobre|del|acerca de)\s+(.+)", raw, flags=re.I)
            if m:
                q = m.group(1).strip(" ?!.")
            elif "educ" in low:
                q = "educación OR escuela OR universidad OR docentes"
            else:
                q = re.sub(r"\b(dame|dime|muestrame|muéstrame|quiero|ver|las|los|noticias?|de|sobre|del|hoy|actuales?)\b", " ", raw, flags=re.I)
                q = re.sub(r"\s+", " ", q).strip(" ?!.") or "noticias de hoy"
            return AssistantResponse(self._get_news(q))

        if low.startswith("busca") or "buscar en internet" in low or "internet" in low and "busca" in low:
            q = re.sub(r"^(busca(en internet)?|buscar en internet)\s*", "", raw, flags=re.I).strip(" :")
            if not q:
                q = raw
            return AssistantResponse(f"Resultado de búsqueda, {self.settings.user_title}:\n\n{format_results(search_web(q))}")

        if "actividad" in low and ("alumno" in low or "clase" in low or "primaria" in low or "secundaria" in low or "matem" in low or "tema" in low):
            req = self._parse_activity(raw)
            return AssistantResponse(generate_activity(req))

        if "correo" in low or "gmail" in low or "bandeja" in low:
            self.pending_action = "gmail_connect" if not self.gmail.email_address else "gmail_fetch"
            if self.pending_action == "gmail_connect":
                return AssistantResponse(
                    f"{self.settings.user_title.capitalize()}, ¿desea agregar o conectar su cuenta de Gmail ahora? Responda Sí o No.",
                    speak=True,
                )
            return AssistantResponse(
                f"{self.settings.user_title.capitalize()}, ¿desea que revise su bandeja de Gmail ahora? Responda Sí o No.",
                speak=True,
            )

        # Fallback to local LLM.
        system = (
            f"Eres Eylan, un asistente útil estilo JARVIS. Responde en español, claro y breve. "
            f"Dirígete siempre al usuario como '{self.settings.user_title}'. "
            "Si el usuario pide correo, recuerda que debes pedir confirmación antes de acceder."
        )
        answer = self.llm.generate(raw, system=system)
        return AssistantResponse(answer)

    def _handle_pending(self, low: str, raw: str) -> AssistantResponse:
        yes = bool(re.search(r"\b(si|sí|s|yes|y|claro|afirmativo|correcto|dale|adelante)\b", low))
        no = bool(re.search(r"\b(no|n|nop|negativo|nel)\b", low))

        if self.pending_action == "gmail_connect":
            if no:
                self.pending_action = None
                return AssistantResponse(f"Entendido, {self.settings.user_title}. No conectaré el correo.", speak=True)
            if yes:
                self.pending_action = "gmail_wait_email"
                return AssistantResponse(
                    f"Perfecto, {self.settings.user_title}. Indique su correo de Gmail.",
                    speak=True,
                )
            return AssistantResponse(f"Responda Sí o No, {self.settings.user_title}. ¿Desea conectar su cuenta de Gmail?", speak=True)

        if self.pending_action == "gmail_wait_email":
            m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", raw)
            email_addr = m.group(0) if m else raw.strip()
            if "@" not in email_addr:
                return AssistantResponse(f"Eso no parece un correo válido, {self.settings.user_title}. Indique su Gmail.", speak=True)
            self.pending_email = email_addr
            saved = self.gmail.load_saved_password(email_addr)
            if saved:
                self.pending_action = "gmail_use_saved"
                return AssistantResponse(
                    f"Encontré una credencial guardada para {email_addr}, {self.settings.user_title}. "
                    "¿Desea usarla para consultar el correo? Responda Sí o No.",
                    speak=True,
                )
            self.pending_action = "gmail_wait_password"
            return AssistantResponse(
                f"Indique la contraseña de aplicación de Gmail para {email_addr}, {self.settings.user_title}. "
                "Se usará solo para esta consulta salvo que confirme guardarla.",
                speak=True,
            )

        if self.pending_action == "gmail_use_saved":
            if no:
                self.pending_action = "gmail_wait_password"
                return AssistantResponse(f"De acuerdo, {self.settings.user_title}. Indique la contraseña de aplicación.", speak=True)
            if yes:
                pwd = self.gmail.load_saved_password(self.pending_email or "")
                if not pwd:
                    self.pending_action = "gmail_wait_password"
                    return AssistantResponse(f"No pude leer la credencial guardada, {self.settings.user_title}. Indique la contraseña de aplicación.", speak=True)
                return self._connect_and_fetch(self.pending_email or "", pwd, ask_save=False)
            return AssistantResponse(f"Responda Sí o No, {self.settings.user_title}. ¿Uso la credencial guardada?", speak=True)

        if self.pending_action == "gmail_wait_password":
            pwd = raw.strip()
            if len(pwd) < 8:
                return AssistantResponse(f"La contraseña parece demasiado corta, {self.settings.user_title}. Verifique e indíquela de nuevo.", speak=True)
            self.pending_action = "gmail_ask_save"
            self._temp_password = pwd  # type: ignore[attr-defined]
            return AssistantResponse(
                f"{self.settings.user_title.capitalize()}, ¿desea guardar esta credencial en el keyring del sistema? Responda Sí o No.",
                speak=True,
            )

        if self.pending_action == "gmail_ask_save":
            if not (yes or no):
                return AssistantResponse(f"Responda Sí o No, {self.settings.user_title}. ¿Guardo la credencial en keyring?", speak=True)
            pwd = getattr(self, "_temp_password", "")
            email_addr = self.pending_email or ""
            if yes:
                try:
                    self.gmail.save_account(email_addr, pwd)
                except Exception:
                    pass
            if hasattr(self, "_temp_password"):
                delattr(self, "_temp_password")
            return self._connect_and_fetch(email_addr, pwd, ask_save=False)

        if self.pending_action == "gmail_fetch":
            if no:
                self.pending_action = None
                return AssistantResponse(f"Entendido, {self.settings.user_title}. No revisaré el correo.", speak=True)
            if yes:
                return self._connect_and_fetch(self.gmail.email_address or "", self.gmail._password or "", ask_save=False)
            return AssistantResponse(f"Responda Sí o No, {self.settings.user_title}. ¿Desea que revise su bandeja?", speak=True)

        self.pending_action = None
        return AssistantResponse(f"Disculpe, {self.settings.user_title}, reinicié el flujo de correo. ¿Qué desea hacer?", speak=True)

    def _connect_and_fetch(self, email_addr: str, password: str, ask_save: bool = False) -> AssistantResponse:
        try:
            self.gmail.connect(email_addr, password)
            items = self.gmail.fetch_recent(limit=25)
            items = GmailClient.sort_items(items, by="date", descending=True)
            self.pending_action = None
            self.pending_email = None
            if not items:
                return AssistantResponse(f"No encontré correos en la bandeja, {self.settings.user_title}.", mails=[], speak=True)
            return AssistantResponse(
                f"He obtenido {len(items)} correos recientes, {self.settings.user_title}. Ordenados por fecha, más reciente primero.",
                mails=items,
                speak=True,
            )
        except Exception as e:
            self.pending_action = None
            return AssistantResponse(
                f"No pude acceder al correo, {self.settings.user_title}. Verifique el Gmail y la contraseña de aplicación. Detalle: {e}",
                speak=True,
            )

    def _get_news(self, query: str) -> str:
        results = search_news(query, api_key=self.settings.news_api_key, region=self.settings.news_region, max_results=6)
        if not results:
            results = search_web(f"noticias {query}", max_results=6)
        if not results:
            return f"No pude obtener noticias en este momento, {self.settings.user_title}."
        title = "Noticias"
        qlow = (query or "").lower()
        if "educ" in qlow:
            title = "Noticias actuales sobre educación"
        else:
            clean = (query or "actualidad").strip()
            if len(clean) > 60:
                clean = clean[:57].rstrip() + "..."
            title = f"Noticias sobre {clean}"
        return f"{title}, {self.settings.user_title}:\n\n{format_results(results)}"

    @staticmethod
    def _parse_activity(text: str) -> ActivityRequest:
        low = text.lower()
        level = "primaria"
        for lvl in ["preescolar", "primaria", "secundaria", "bachillerato", "universidad"]:
            if lvl in low:
                level = lvl
                break
        duration = 30
        m = re.search(r"(\d+)\s*(min|minutos)", low)
        if m:
            duration = int(m.group(1))
        topic = "el tema indicado"
        m2 = re.search(r"sobre\s+(.+?)(?:\s+para\s+|\s+de\s+\d+\s*(?:min|minutos)|[,.]|$)", text, flags=re.I)
        if m2:
            topic = m2.group(1).strip()
        subject = "general"
        for sub in ["matemáticas", "matematicas", "ciencias", "lengua", "historia", "tecnología", "tecnologia", "inglés", "ingles"]:
            if sub in low:
                subject = sub
                break
        return ActivityRequest(topic=topic, level=level, subject=subject, duration_minutes=duration)
