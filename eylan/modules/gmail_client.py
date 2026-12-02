from __future__ import annotations

import imaplib
import email
import email.utils
from dataclasses import dataclass
from datetime import datetime
from email.header import decode_header, make_header
from typing import Optional

try:
    import keyring  # type: ignore
except Exception:  # pragma: no cover
    keyring = None


SERVICE_NAME = "eylan-gmail"


@dataclass
class MailItem:
    uid: str
    subject: str
    sender: str
    date: datetime
    date_raw: str

    def as_row(self) -> dict:
        return {
            "date": self.date.strftime("%Y-%m-%d %H:%M"),
            "subject": self.subject,
            "sender": self.sender,
            "uid": self.uid,
        }


class GmailClient:
    def __init__(self, host: str = "imap.gmail.com", port: int = 993) -> None:
        self.host = host
        self.port = port
        self.email_address: Optional[str] = None
        self._password: Optional[str] = None

    def has_saved_account(self, email_address: str) -> bool:
        if not keyring:
            return False
        try:
            return keyring.get_password(SERVICE_NAME, email_address) is not None
        except Exception:
            return False

    def save_account(self, email_address: str, password: str) -> None:
        if not keyring:
            raise RuntimeError("keyring no está disponible")
        keyring.set_password(SERVICE_NAME, email_address, password)

    def load_saved_password(self, email_address: str) -> Optional[str]:
        if not keyring:
            return None
        try:
            return keyring.get_password(SERVICE_NAME, email_address)
        except Exception:
            return None

    def clear_saved_password(self, email_address: str) -> None:
        if not keyring:
            return
        try:
            keyring.delete_password(SERVICE_NAME, email_address)
        except Exception:
            pass

    def connect(self, email_address: str, password: str) -> None:
        # Validate credentials by logging in.
        imap = imaplib.IMAP4_SSL(self.host, self.port)
        try:
            imap.login(email_address, password)
        finally:
            try:
                imap.logout()
            except Exception:
                pass
        self.email_address = email_address
        self._password = password

    def fetch_recent(self, limit: int = 25) -> list[MailItem]:
        if not self.email_address or not self._password:
            raise RuntimeError("No hay cuenta Gmail conectada.")
        imap = imaplib.IMAP4_SSL(self.host, self.port)
        try:
            imap.login(self.email_address, self._password)
            imap.select("INBOX")
            status, data = imap.uid("search", None, "ALL")
            if status != "OK":
                return []
            uids = data[0].split()
            selected = uids[-limit:]
            items: list[MailItem] = []
            for uid in reversed(selected):
                status, msg_data = imap.uid("fetch", uid, "(RFC822.HEADER)")
                if status != "OK" or not msg_data or not msg_data[0]:
                    continue
                raw = msg_data[0][1]
                msg = email.message_from_bytes(raw)
                subject = str(make_header(decode_header(msg.get("Subject", "(Sin asunto)"))))
                sender = str(make_header(decode_header(msg.get("From", "(Desconocido)"))))
                date_raw = msg.get("Date", "")
                dt = self._parse_date(date_raw)
                items.append(MailItem(uid=uid.decode(), subject=subject, sender=sender, date=dt, date_raw=date_raw))
            return items
        finally:
            try:
                imap.logout()
            except Exception:
                pass

    @staticmethod
    def sort_items(items: list[MailItem], by: str = "date", descending: bool = True) -> list[MailItem]:
        if by == "subject":
            return sorted(items, key=lambda x: (x.subject or "").lower(), reverse=descending)
        return sorted(items, key=lambda x: x.date, reverse=descending)

    @staticmethod
    def _parse_date(value: str) -> datetime:
        try:
            dt = email.utils.parsedate_to_datetime(value)
            if dt.tzinfo:
                return dt.astimezone().replace(tzinfo=None)
            return dt
        except Exception:
            return datetime.min


def keyring_available_for(email_address: str) -> bool:
    if not keyring:
        return False
    try:
        return keyring.get_password(SERVICE_NAME, email_address) is not None
    except Exception:
        return False


def clear_saved_gmail(email_address: str) -> None:
    if not keyring:
        return
    try:
        keyring.delete_password(SERVICE_NAME, email_address)
    except Exception:
        pass
