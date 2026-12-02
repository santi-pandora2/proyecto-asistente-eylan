from __future__ import annotations

import re
import webbrowser
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import quote_plus

from config.settings import Settings
from modules.activities import ActivityRequest, generate_activity
from modules.education_news import get_education_news, search_news
from modules.gmail_client import GmailClient, MailItem, clear_saved_gmail, keyring_available_for
from modules.web_search import SearchResult, format_results, search_web
from .llm_local import LocalLLM


@dataclass
class AssistantResponse:
    text: str
    mails: list[MailItem] = field(default_factory=list)
    speak: bool = True
    speak_text: str = ""
    close_app: bool = False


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

        # Despedida: responder y cerrar app
        if re.search(r"\b(adios|adiós|chao|hasta luego|hasta pronto|nos vemos|me despido|hasta la próxima|hasta la proxima|bye)\b", low):
            msg = f"Hasta luego, {self.settings.user_title}. Que tenga un excelente día."
            return AssistantResponse(msg, speak=True, close_app=True)

        # Saludos / charla breve
        greeting = bool(re.search(r"\b(hola|buenas|buenos dias|buenos días|buenas tardes|buenas noches|hey|saludos)\b", low))
        how_are_you = bool(re.search(r"(como has estado|cómo has estado|como estas|cómo estás|como te va|qué tal|que tal|como andas|cómo andas|como se encuentra|cómo se encuentra|como esta usted|cómo está usted)", low))
        if greeting or how_are_you:
            if how_are_you:
                msg = f"Estoy muy bien, {self.settings.user_title}, gracias por preguntar. ¿En qué puedo ayudarle hoy?"
            else:
                msg = f"Hola, {self.settings.user_title}. Estoy bien y listo para ayudarle. ¿Qué necesita?"
            # Si en el mismo mensaje pide noticias u otra cosa, procesamos también.
            if "noticia" in low or "noticias" in low:
                q = raw
                m = re.search(r"noticias?\s+(?:de|sobre|del|acerca de)\s+(.+)", raw, flags=re.I)
                if m:
                    q = m.group(1).strip(" ?!.")
                elif "educ" in low:
                    q = "educación OR escuela OR universidad OR docentes"
                else:
                    q2 = re.sub(r"\b(hola|buenas|buenos dias|buenos días|buenas tardes|buenas noches|hey|saludos|eylan|como has estado|cómo has estado|como estas|cómo estás|como te va|qué tal|que tal|dame|dime|muestrame|muéstrame|quiero|ver|las|los|por favor|noticias?|de|sobre|del|hoy|actuales?)\b", " ", raw, flags=re.I)
                    q2 = re.sub(r"\s+", " ", q2).strip(" ?!.")
                    q = q2 or "noticias de hoy"
                return AssistantResponse(msg + "\n\n" + self._get_news(q))
            if self._is_search_request(low):
                q = self._extract_search_query(raw)
                if q:
                    self._open_google(q)
                    return AssistantResponse(
                        msg + f"\n\nBuscando en internet \"{q}\", {self.settings.user_title}. Abrí Google en el navegador.\n\n{format_results(search_web(q))}"
                    )
            return AssistantResponse(msg)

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

        if ("juego" in low or "juegos" in low) and ("ingl" in low or "english" in low):
            return self._english_classroom_games()

        if self._is_search_request(low):
            q = self._extract_search_query(raw)
            if not q:
                self.pending_action = "web_search_query"
                return AssistantResponse(f"¿Qué desea que busque en internet, {self.settings.user_title}? Escríbalo, por favor.", speak=True)
            return self._do_web_search(q)

        if "actividad" in low and ("alumno" in low or "clase" in low or "primaria" in low or "secundaria" in low or "matem" in low or "tema" in low):
            req = self._parse_activity(raw)
            return AssistantResponse(generate_activity(req))

        if "correo" in low or "gmail" in low or "bandeja" in low:
            email_in_msg = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", raw)
            wants_other = bool(re.search(r"\b(otra|otro|cambiar|diferente|nueva cuenta|agregar cuenta|conectar otra|otro correo|otra cuenta)\b", low))
            if not self.gmail.email_address or wants_other or email_in_msg:
                self.pending_action = "gmail_connect"
                if email_in_msg:
                    # Dejar que el manejador de gmail_connect tome el correo.
                    return self._handle_pending(low, raw)
                return AssistantResponse(
                    f"{self.settings.user_title.capitalize()}, ¿desea agregar o conectar una cuenta de Gmail? Responda Sí o No. Puede usar cualquier cuenta.",
                    speak=True,
                )
            self.pending_action = "gmail_fetch"
            return AssistantResponse(
                f"{self.settings.user_title.capitalize()}, tengo conectada la cuenta {self.gmail.email_address}. "
                "¿Desea revisar su bandeja, o conectar otra cuenta? Responda 'revisar', 'otra' o 'no'.",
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
            # Si el usuario ya escribió un correo en este mensaje, tomarlo directamente.
            m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", raw)
            if m and not yes:
                email_addr = m.group(0)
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
            if yes:
                self.pending_action = "gmail_wait_email"
                return AssistantResponse(
                    f"Perfecto, {self.settings.user_title}. Indique el correo de Gmail que desea conectar (puede ser cualquier cuenta).",
                    speak=True,
                )
            return AssistantResponse(f"Responda Sí o No, {self.settings.user_title}. ¿Desea conectar una cuenta de Gmail?", speak=True)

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
                f"Para conectar {email_addr}, {self.settings.user_title}, necesita una contraseña de aplicación de Google (no su contraseña normal).\n\n"
                "Pasos:\n"
                "1) Vaya a https://myaccount.google.com/security y active la Verificación en 2 pasos.\n"
                "2) Luego vaya a https://myaccount.google.com/apppasswords\n"
                "3) En 'Nombre de la app' escriba Eylan y pulse Crear.\n"
                "4) Google le mostrará una contraseña de 16 caracteres; cópiela y péguela aquí.\n\n"
                "Cuando la tenga, indíquela en el chat.",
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

        if self.pending_action == "web_search_query":
            if no or "cancelar" in low:
                self.pending_action = None
                return AssistantResponse(f"Búsqueda cancelada, {self.settings.user_title}.", speak=True)
            q = raw.strip()
            if not q:
                return AssistantResponse(f"¿Qué desea que busque en internet, {self.settings.user_title}?", speak=True)
            self.pending_action = None
            return self._do_web_search(q)

        if self.pending_action == "gmail_fetch":
            if no:
                self.pending_action = None
                return AssistantResponse(f"Entendido, {self.settings.user_title}. No revisaré el correo.", speak=True)
            if "otra" in low or "otro" in low or "cambiar" in low or "conectar" in low:
                self.pending_action = "gmail_connect"
                return AssistantResponse(
                    f"De acuerdo, {self.settings.user_title}. ¿Desea conectar otra cuenta de Gmail? Responda Sí o No.",
                    speak=True,
                )
            if yes or "revis" in low or "bandeja" in low or "leer" in low:
                return self._connect_and_fetch(self.gmail.email_address or "", self.gmail._password or "", ask_save=False)
            return AssistantResponse(
                f"Responda 'revisar' para leer {self.gmail.email_address}, 'otra' para conectar otra cuenta, o 'no' para cancelar, {self.settings.user_title}.",
                speak=True,
            )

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
            err = str(e)
            self.pending_action = None
            self.pending_email = None
            # Si falla por credenciales, limpiar contraseña guardada para no reintentar con una mala.
            if "Application-specific password required" in err or "AUTHENTICATIONFAILED" in err.upper() or "Invalid credentials" in err:
                try:
                    if self.gmail.email_address and keyring_available_for(self.gmail.email_address):
                        clear_saved_gmail(self.gmail.email_address)
                except Exception:
                    pass
                self.gmail._password = None
                return AssistantResponse(
                    f"No pude acceder al correo, {self.settings.user_title}. Gmail rechazó la credencial.\n\n"
                    "Necesita una contraseña de aplicación (no su contraseña normal):\n"
                    "1) Vaya a https://myaccount.google.com/security y active la Verificación en 2 pasos.\n"
                    "2) Vaya a https://myaccount.google.com/apppasswords\n"
                    "3) Cree una con nombre 'Eylan', copie la contraseña de 16 caracteres y péguela aquí.\n\n"
                    "Cuando la tenga, dígame 'revisa mi correo' para volver a intentarlo.\n"
                    f"Detalle: {err}",
                    speak=True,
                )
            return AssistantResponse(
                f"No pude acceder al correo, {self.settings.user_title}. Verifique la conexión y la contraseña de aplicación. Detalle: {err}",
                speak=True,
            )

    @staticmethod
    def _is_search_request(low: str) -> bool:
        return bool(
            low.startswith("busca")
            or "buscar en internet" in low
            or "buscar en google" in low
            or "búscame" in low
            or "buscame" in low
            or ("internet" in low and "busca" in low)
            or ("google" in low and "busca" in low)
        )

    @staticmethod
    def _extract_search_query(text: str) -> str:
        raw = (text or "").strip()
        q = re.sub(
            r"^(hola[,\s]*)?(eylan[,\s]*)?(por favor[,\s]*)?(puedes\s+)?(buscar\s+en\s+internet|buscar\s+en\s+google|busca\s+en\s+internet|busca\s+en\s+google|búscame\s+en\s+internet|buscame\s+en\s+internet|búscame|buscame|busca)\s*",
            "",
            raw,
            flags=re.I,
        ).strip(" :?.!\"'")
        # Quitar prefijos/sufijos comunes residuales
        q = re.sub(r"^(en\s+google|en\s+internet|sobre)\s+", "", q, flags=re.I)
        q = re.sub(r"\s+(en\s+google|en\s+internet)\s*$", "", q, flags=re.I).strip(" :?.!\"'")
        # Si quedó vacío o es algo genérico, no devolver consulta.
        if not q or q.lower() in {"internet", "google", "algo", "cosas"}:
            return ""
        return q

    @staticmethod
    def _open_google(query: str) -> None:
        url = f"https://www.google.com/search?q={quote_plus(query)}&hl=es-419"
        webbrowser.open(url)

    def _summarize_results(self, query: str, results: list[SearchResult]) -> str:
        if not results:
            return ""
        context = "\n".join(
            f"- {r.title}: {r.snippet}" for r in results[:5] if (r.title or r.snippet)
        ).strip()
        if context:
            prompt = (
                f"Resume en español, de forma clara y breve, qué se encontró sobre: \"{query}\".\n"
                "Usa solo la información proporcionada. Responde en 3 a 5 frases como máximo. "
                "Si es un concepto, evento o tema (por ejemplo 9/11), explica qué es/qué pasó de forma directa. "
                "No inventes datos.\n\n"
                f"Información:\n{context}"
            )
            try:
                summary = self.llm.generate(
                    prompt,
                    system=f"Eres Eylan, un asistente útil. Responde en español, claro y breve. Dirígete al usuario como '{self.settings.user_title}'.",
                )
                if summary and "No pude contactar el modelo local" not in summary and "Sin respuesta del modelo" not in summary:
                    return summary.strip()
            except Exception:
                pass

        # Fallback sin LLM: resumen extractivo a partir de snippets.
        snippets = [r.snippet.strip() for r in results if r.snippet and r.snippet.strip()]
        if snippets:
            text = " ".join(snippets[:2])
            text = re.sub(r"\s+", " ", text).strip()
            if len(text) > 500:
                text = text[:497].rstrip() + "..."
            return text
        titles = [r.title.strip() for r in results if r.title and r.title.strip()]
        if titles:
            return f"Encontré información sobre {query}: " + "; ".join(titles[:3]) + "."
        return ""

    def _do_web_search(self, query: str) -> AssistantResponse:
        self._open_google(query)
        results = search_web(query)
        web_results = format_results(results)
        summary = self._summarize_results(query, results)

        if summary:
            text = (
                f"Busqué \"{query}\" en internet, {self.settings.user_title}. Abrí Google en el navegador.\n\n"
                f"Resumen:\n{summary}\n\n"
                f"Fuentes:\n{web_results}"
            )
            speak = f"Esto es lo que encontré sobre {query}, {self.settings.user_title}. {summary}"
            return AssistantResponse(text=text, speak=True, speak_text=speak)

        return AssistantResponse(
            f"Busqué \"{query}\" en internet, {self.settings.user_title}. Abrí Google en el navegador.\n\n{web_results}",
            speak=True,
        )

    def _summarize_url(self, url: str, topic: str) -> str:
        try:
            import requests
            from bs4 import BeautifulSoup

            resp = requests.get(url, headers={"User-Agent": "Eylan/1.0"}, timeout=10)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
                tag.decompose()
            text = " ".join(soup.get_text(" ", strip=True).split())
            if len(text) > 6000:
                text = text[:6000]
            if not text:
                return ""

            prompt = (
                f"Resume en español, de forma clara y breve, las actividades/ejercicios que se pueden hacer según esta página sobre: {topic}.\n"
                "Devuelve 4 a 8 viñetas cortas. Cada viñeta debe indicar la actividad y para qué sirve. "
                "Usa solo la información proporcionada. No inventes.\n\n"
                f"Contenido de la página:\n{text}"
            )
            summary = self.llm.generate(
                prompt,
                system=f"Eres Eylan, un asistente útil. Responde en español, claro y breve. Dirígete al usuario como '{self.settings.user_title}'.",
            )
            if summary and "No pude contactar el modelo local" not in summary and "Sin respuesta del modelo" not in summary:
                return summary.strip()
        except Exception:
            pass
        return ""

    def _english_classroom_games(self) -> AssistantResponse:
        url = "https://www.ejerciciosinteractivosonline.com/ingles/#google_vignette"
        page_summary = self._summarize_url(url, "actividades y ejercicios de inglés para el aula")

        games = [
            "**Simon Says**: practicar verbos y partes del cuerpo; los alumnos obedecen solo si la orden empieza con “Simon says”.",
            "**Bingo de vocabulario**: repasar palabras por temas (colores, animales, comida) marcando imágenes o palabras.",
            "**Hangman (Ahorcado)**: practicar ortografía y vocabulario adivinando letras.",
            "**Charades / Mímicas**: practicar verbos y expresiones; un alumno actúa y los demás responden en inglés.",
            "**Word Chain**: ampliar vocabulario encadenando palabras por la última letra.",
            "**Hot Potato con preguntas**: practicar speaking; al parar la música, el alumno responde una pregunta simple en inglés.",
        ]
        games_text = "\n".join(f"- {g}" for g in games)

        text = (
            f"Actividades y juegos de inglés para el aula, {self.settings.user_title}:\n\n"
            f"**Resumen de actividades que puede hacer:**\n{games_text}\n\n"
            f"**Recurso recomendado:** {url}\n"
        )

        if page_summary:
            text += f"\n**Resumen del recurso web:**\n{page_summary}\n"
        else:
            text += (
                "\n**Resumen del recurso web:**\n"
                "- Ejercicios interactivos de inglés para practicar gramática y vocabulario.\n"
                "- Actividades online útiles para reforzar lo trabajado en clase.\n"
                "- Puede usarlas como apoyo, tarea o práctica guiada en el aula.\n"
            )

        speak = (
            f"Le comparto un resumen de actividades de inglés para el aula, {self.settings.user_title}. "
            "Incluye juegos como Simon Says, bingo de vocabulario, ahorcado, mímicas, cadena de palabras y preguntas con hot potato. "
            "También le dejé el recurso web con ejercicios interactivos."
        )
        return AssistantResponse(text=text, speak=True, speak_text=speak)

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
