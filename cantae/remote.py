"""Celular como controle remoto: pareamento por token, comandos e status."""

from __future__ import annotations

import re
import secrets
import socket
import threading
from collections import deque
from pathlib import Path

PORT = 8765
LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}

# O que um aparelho da rede (não o próprio computador) pode acessar.
_PHONE_ALLOWED = [
    re.compile(p)
    for p in (
        r"^/remote\.html$",
        r"^/css/style\.css$",
        r"^/js/(theme|remote|api)\.js$",
        r"^/favicon\.svg$",
        r"^/api/songs$",
        r"^/api/ranking$",
        r"^/api/players$",
        r"^/api/remote/(command|status)$",
        r"^/library/[a-z0-9-]+/capa\.jpg$",
    )
]

COMMAND_TYPES = {"start", "pause", "end", "next"}


def is_local(host: str | None) -> bool:
    return (host or "") in LOCAL_HOSTS


def phone_may_access(path: str) -> bool:
    return any(p.match(path) for p in _PHONE_ALLOWED)


def lan_ip() -> str:
    """IP do computador na rede local (não envia nada pela rede)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def qr_svg(text: str) -> str:
    import segno

    return segno.make(text, error="m").svg_inline(scale=6, dark="#252d25", light="#f5ebdd", border=2)


class RemoteHub:
    def __init__(self, token_file: Path | None = None):
        self._lock = threading.Lock()
        self._token_file = token_file
        self.token: str | None = None
        if token_file and token_file.is_file():
            # O celular já pareado continua valendo depois de reiniciar o Cantaê!
            self.token = token_file.read_text(encoding="utf-8").strip() or None
        self._commands: deque[dict] = deque(maxlen=20)
        self._status: dict = {"screen": "library"}

    def pair(self) -> str:
        """Gera um token novo; o celular anterior perde o controle."""
        with self._lock:
            self.token = secrets.token_urlsafe(12)
            self._commands.clear()
            if self._token_file:
                self._token_file.parent.mkdir(parents=True, exist_ok=True)
                self._token_file.write_text(self.token, encoding="utf-8")
            return self.token

    def valid(self, token: str | None) -> bool:
        return bool(self.token) and secrets.compare_digest(str(token or ""), self.token)

    def push(self, token: str | None, cmd: dict) -> None:
        if not self.valid(token):
            raise PermissionError
        if cmd.get("type") not in COMMAND_TYPES:
            raise ValueError("Comando desconhecido")
        with self._lock:
            self._commands.append(cmd)

    def take(self) -> list[dict]:
        with self._lock:
            out = list(self._commands)
            self._commands.clear()
            return out

    def set_status(self, status: dict) -> None:
        with self._lock:
            self._status = dict(status)

    def status(self) -> dict:
        with self._lock:
            return dict(self._status)
