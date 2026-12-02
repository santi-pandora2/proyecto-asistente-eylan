from __future__ import annotations

import html
import subprocess
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from assistant.core import EylanAssistant
from assistant.voice_stt import SpeechToText
from assistant.voice_tts import TextToSpeech
from config.settings import Settings


class VoiceListenWorker(QThread):
    result = Signal(str)
    error = Signal(str)

    def __init__(self, stt: SpeechToText) -> None:
        super().__init__()
        self.stt = stt

    def run(self) -> None:
        try:
            text = self.stt.listen_once(seconds=6)
            self.result.emit(text)
        except Exception as e:
            self.error.emit(str(e))


class AssistantWorker(QThread):
    result = Signal(object)
    error = Signal(str)

    def __init__(self, assistant: EylanAssistant, text: str) -> None:
        super().__init__()
        self.assistant = assistant
        self.text = text

    def run(self) -> None:
        try:
            self.result.emit(self.assistant.handle(self.text))
        except Exception as e:
            self.error.emit(str(e))


class EylanWindow(QMainWindow):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.assistant = EylanAssistant(settings)
        self.tts = TextToSpeech(
            engine=settings.tts_engine,
            voice=settings.tts_voice,
            sapi_match=settings.tts_sapi_match,
            rate=settings.tts_rate,
            command_template=settings.tts_command,
        )
        self.stt = SpeechToText()
        self.listen_worker: VoiceListenWorker | None = None
        self.assistant_worker: AssistantWorker | None = None

        self.setWindowTitle("Eylan - Asistente HUD")
        self.resize(1180, 720)
        self._set_window_icon()
        self._load_theme()
        self._build_ui()
        greeting = self.assistant.greet()
        self._append_chat("Eylan", greeting)
        self.tts.speak(greeting)

    def _set_window_icon(self) -> None:
        icon_path = Path(__file__).resolve().parents[1] / "eylan.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

    def _load_theme(self) -> None:
        qss_path = Path(__file__).resolve().parent / "theme.qss"
        if qss_path.exists():
            self.setStyleSheet(qss_path.read_text(encoding="utf-8"))

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(root)
        self.setCentralWidget(scroll)

        header = QGroupBox("EYLAN HUD")
        header_layout = QVBoxLayout(header)
        title = QLabel("EYLAN")
        title.setObjectName("Header")
        subtitle = QLabel("Asistente personal estilo JARVIS | Tratamiento: señor | Voz y texto | Kali/Windows")
        subtitle.setObjectName("SubHeader")
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)

        splitter = QSplitter(Qt.Horizontal)

        # Left panel
        left = QFrame()
        left.setObjectName("MainFrame")
        left_layout = QVBoxLayout(left)
        g_status = QGroupBox("Estado")
        status_layout = QVBoxLayout(g_status)
        self.lbl_status = QLabel("Estado: en espera")
        self.lbl_status.setObjectName("Status")
        status_layout.addWidget(self.lbl_status)
        status_layout.addWidget(QLabel("Hablar: activa el micrófono (5 segundos).\nEl asistente responde por voz y texto."))
        self.lbl_voice = QLabel(f"Voz: {self.tts.describe()}")
        self.lbl_voice.setObjectName("SubHeader")
        self.lbl_voice.setWordWrap(True)
        status_layout.addWidget(self.lbl_voice)
        self.btn_mic_big = QPushButton("🎤 Hablar con Eylan")
        self.btn_mic_big.setMinimumHeight(44)
        self.btn_mic_big.clicked.connect(self._on_listen)
        status_layout.addWidget(self.btn_mic_big)
        btn_help = QPushButton("Mostrar comandos de ejemplo")
        btn_help.clicked.connect(self._show_help)
        status_layout.addWidget(btn_help)
        left_layout.addWidget(g_status)

        g_actions = QGroupBox("Acciones rápidas")
        actions_layout = QVBoxLayout(g_actions)
        for txt, cmd in [
            ("Noticias de educación", "noticias de educación"),
            ("Juegos de inglés en aula", "dame ejemplos de juegos que el docente de inglés pueda hacer en el aula con sus alumnos"),
            ("Buscar en internet", "__focus_search__"),
            ("Revisar correo", "revisa mi correo"),
        ]:
            b = QPushButton(txt)
            if cmd == "__focus_search__":
                b.clicked.connect(self._focus_search)
            else:
                b.clicked.connect(lambda _, c=cmd: self._handle_input(c))
            actions_layout.addWidget(b)
        left_layout.addWidget(g_actions)
        left_layout.addStretch()

        # Center panel
        center = QFrame()
        center.setObjectName("MainFrame")
        center_layout = QVBoxLayout(center)
        g_chat = QGroupBox("Conversación")
        chat_layout = QVBoxLayout(g_chat)
        self.chat_view = QTextEdit()
        self.chat_view.setReadOnly(True)
        chat_layout.addWidget(self.chat_view)
        input_row = QHBoxLayout()
        self.txt_input = QLineEdit()
        self.txt_input.setPlaceholderText("Escriba su solicitud, señor...")
        self.txt_input.returnPressed.connect(self._on_send)
        self.btn_send = QPushButton("Enviar")
        self.btn_send.clicked.connect(self._on_send)
        self.btn_listen = QPushButton("🎤 Micrófono")
        self.btn_listen.setToolTip("Escuchar por micrófono (5 segundos)")
        self.btn_listen.clicked.connect(self._on_listen)
        input_row.addWidget(self.txt_input, 1)
        input_row.addWidget(self.btn_send)
        input_row.addWidget(self.btn_listen)
        chat_layout.addLayout(input_row)
        center_layout.addWidget(g_chat)

        # Right panel
        right = QFrame()
        right.setObjectName("MainFrame")
        right_layout = QVBoxLayout(right)
        g_mail = QGroupBox("Correo (Gmail)")
        mail_layout = QVBoxLayout(g_mail)
        mail_layout.addWidget(QLabel("Permiso obligatorio: Eylan siempre pregunta antes de agregar/consultar correo."))
        sort_row = QHBoxLayout()
        sort_row.addWidget(QLabel("Ordenar por:"))
        self.cmb_sort = QComboBox()
        self.cmb_sort.addItem("Fecha (más reciente)", ("date", True))
        self.cmb_sort.addItem("Fecha (más antiguo)", ("date", False))
        self.cmb_sort.addItem("Título A-Z", ("subject", False))
        self.cmb_sort.addItem("Título Z-A", ("subject", True))
        self.cmb_sort.currentIndexChanged.connect(self._refresh_mail_table)
        sort_row.addWidget(self.cmb_sort, 1)
        mail_layout.addLayout(sort_row)
        self.tbl_mail = QTableWidget(0, 3)
        self.tbl_mail.setHorizontalHeaderLabels(["Fecha", "Título/Asunto", "Remitente"])
        self.tbl_mail.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tbl_mail.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        mail_layout.addWidget(self.tbl_mail)
        self.btn_clear_mail = QPushButton("Limpiar bandeja")
        self.btn_clear_mail.setObjectName("Danger")
        self.btn_clear_mail.clicked.connect(self._clear_mail)
        mail_layout.addWidget(self.btn_clear_mail)
        right_layout.addWidget(g_mail)

        splitter.addWidget(left)
        splitter.addWidget(center)
        splitter.addWidget(right)
        splitter.setSizes([280, 540, 360])

        layout.addWidget(header)
        layout.addWidget(splitter, 1)

        self._mail_items = []

    def _test_voice(self) -> None:
        self.tts.speak(
            f"Prueba de voz, {self.settings.user_title}. Soy Eylan, su asistente personal. "
            "La voz está funcionando correctamente."
        )
        self._append_chat("Eylan", f"Probando voz ({self.tts.describe()}), {self.settings.user_title}.")

    def _show_help(self) -> None:
        msg = (
            "Ejemplos de comandos, señor:\n\n"
            "- \"noticias de educación\"\n"
            "- \"crea una actividad de ciencias sobre el agua para primaria de 40 minutos\"\n"
            "- \"busca en internet qué es aprendizaje basado en proyectos\"\n"
            "- \"revisa mi correo\" (Eylan le pedirá confirmación primero)\n\n"
            "Para correo Gmail se usa contraseña de aplicación (IMAP)."
        )
        QMessageBox.information(self, "Comandos de ejemplo", msg)

    def _append_chat(self, sender: str, text: str) -> None:
        safe = html.escape(text).replace("\n", "<br>")
        self.chat_view.append(f"<b>{sender}:</b> {safe}")
        self.chat_view.append("")

    def _set_status(self, text: str, warn: bool = False) -> None:
        self.lbl_status.setText(f"Estado: {text}")
        self.lbl_status.setObjectName("StatusWarn" if warn else "Status")
        self.lbl_status.style().unpolish(self.lbl_status)
        self.lbl_status.style().polish(self.lbl_status)

    def _focus_search(self) -> None:
        self.assistant.pending_action = "web_search_query"
        self.txt_input.setPlaceholderText("Escriba qué desea buscar en internet, señor...")
        self.txt_input.setFocus()
        self._set_status("listo para buscar en internet")
        self._append_chat("Eylan", f"¿Qué desea que busque en internet, {self.settings.user_title}? Escríbalo y pulse Enviar.")

    def _on_send(self) -> None:
        text = self.txt_input.text().strip()
        if not text:
            return
        self.txt_input.clear()
        self._handle_input(text)

    def _handle_input(self, text: str) -> None:
        if self.assistant_worker and self.assistant_worker.isRunning():
            return
        self._append_chat("Usted", text)
        self._set_status("procesando...")
        self.btn_send.setEnabled(False)
        self._set_mic_enabled(False)
        self.assistant_worker = AssistantWorker(self.assistant, text)
        self.assistant_worker.result.connect(self._on_assistant_result)
        self.assistant_worker.error.connect(self._on_assistant_error)
        self.assistant_worker.start()

    def _on_assistant_result(self, res) -> None:
        self._append_chat("Eylan", res.text)
        if res.mails:
            self._mail_items = res.mails
            self._refresh_mail_table()
        if res.speak:
            self.tts.speak(res.speak_text or res.text)
        if getattr(res, "close_app", False):
            self._set_status("cerrando...")
            self.btn_send.setEnabled(False)
            self._set_mic_enabled(False)
            self.txt_input.setEnabled(False)
            QTimer.singleShot(3500, self.close)
            return
        self._set_status("en espera")
        self.btn_send.setEnabled(True)
        self._set_mic_enabled(True)

    def _on_assistant_error(self, err: str) -> None:
        self._append_chat("Eylan", f"Ha ocurrido un error, {self.settings.user_title}: {err}")
        self._set_status("error", warn=True)
        self.btn_send.setEnabled(True)
        self._set_mic_enabled(True)

    def _set_mic_enabled(self, enabled: bool, listening: bool = False) -> None:
        self.btn_listen.setEnabled(enabled)
        if hasattr(self, "btn_mic_big"):
            self.btn_mic_big.setEnabled(enabled)
        if listening:
            self.btn_listen.setText("Escuchando...")
            if hasattr(self, "btn_mic_big"):
                self.btn_mic_big.setText("Escuchando...")
        else:
            self.btn_listen.setText("🎤 Micrófono")
            if hasattr(self, "btn_mic_big"):
                self.btn_mic_big.setText("🎤 Hablar con Eylan")

    def _on_listen(self) -> None:
        if self.listen_worker and self.listen_worker.isRunning():
            return
        self._set_status("escuchando (6 segundos)... hable ahora", warn=True)
        self._append_chat("Eylan", f"Le escucho, {self.settings.user_title}... hable ahora.")
        self._set_mic_enabled(False, listening=True)
        self.listen_worker = VoiceListenWorker(self.stt)
        self.listen_worker.result.connect(self._on_listen_result)
        self.listen_worker.error.connect(self._on_listen_error)
        self.listen_worker.start()

    def _on_listen_result(self, text: str) -> None:
        self._set_mic_enabled(True, listening=False)
        if not text.strip():
            self._set_status("no se detectó voz", warn=True)
            self._append_chat("Eylan", f"No detecté voz, {self.settings.user_title}. Intente de nuevo, hable cerca del micrófono.")
            return
        self._set_status("en espera")
        self.txt_input.setText(text)
        self._handle_input(text)

    def _on_listen_error(self, err: str) -> None:
        self._set_mic_enabled(True, listening=False)
        self._set_status(f"error de voz: {err[:80]}", warn=True)
        self._append_chat("Eylan", f"No se pudo capturar voz, {self.settings.user_title}. {err}")
        QMessageBox.warning(self, "Voz", f"No se pudo capturar voz, señor.\n{err}")

    def _refresh_mail_table(self) -> None:
        by, desc = self.cmb_sort.currentData()
        items = list(self._mail_items)
        if items:
            from modules.gmail_client import GmailClient
            items = GmailClient.sort_items(items, by=by, descending=desc)
        self.tbl_mail.setRowCount(len(items))
        for i, item in enumerate(items):
            self.tbl_mail.setItem(i, 0, QTableWidgetItem(item.as_row()["date"]))
            self.tbl_mail.setItem(i, 1, QTableWidgetItem(item.as_row()["subject"]))
            self.tbl_mail.setItem(i, 2, QTableWidgetItem(item.as_row()["sender"]))

    def _clear_mail(self) -> None:
        self._mail_items = []
        self.tbl_mail.setRowCount(0)
        self._append_chat("Eylan", f"Lista de correos limpiada en la interfaz, {self.settings.user_title}.")
