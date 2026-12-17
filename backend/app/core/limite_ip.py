"""Limite de consultas por IP, em memoria, para os endpoints publicos de consulta.

Janela deslizante por IP. Estado por processo (cada worker conta o seu), o que
basta como freio contra varredura. A memoria e limitada: IP sem entradas
recentes e descartado e o numero de IPs rastreados tem teto.
"""
import threading
import time
from collections import deque
from typing import Callable

from fastapi import HTTPException, Request

from app.core.config import settings

MAX_IPS = 10_000


class LimiteIP:
    def __init__(
        self,
        limite: int,
        janela_s: float,
        relogio: Callable[[], float] = time.monotonic,
        max_ips: int = MAX_IPS,
    ):
        self.limite = limite
        self.janela_s = janela_s
        self._relogio = relogio
        self._max_ips = max_ips
        self._por_ip: dict[str, deque[float]] = {}
        self._ultima_poda = relogio()
        self._lock = threading.Lock()

    def _podar(self, agora: float) -> None:
        corte = agora - self.janela_s
        for ip in list(self._por_ip):
            fila = self._por_ip[ip]
            while fila and fila[0] <= corte:
                fila.popleft()
            if not fila:
                del self._por_ip[ip]

    def permitir(self, ip: str) -> bool:
        with self._lock:
            agora = self._relogio()
            corte = agora - self.janela_s
            if agora - self._ultima_poda >= self.janela_s:
                self._podar(agora)
                self._ultima_poda = agora
            fila = self._por_ip.get(ip)
            if fila is not None:
                while fila and fila[0] <= corte:
                    fila.popleft()
                if not fila:
                    del self._por_ip[ip]
                    fila = None
            if fila is None:
                if len(self._por_ip) >= self._max_ips:
                    self._podar(agora)
                while len(self._por_ip) >= self._max_ips:
                    # Ainda cheio: expulsa o IP cuja ultima consulta e a mais antiga.
                    velho = min(self._por_ip, key=lambda k: self._por_ip[k][-1])
                    del self._por_ip[velho]
                fila = self._por_ip.setdefault(ip, deque())
            if len(fila) >= self.limite:
                return False
            fila.append(agora)
            return True

    def reiniciar(self) -> None:
        with self._lock:
            self._por_ip.clear()
            self._ultima_poda = self._relogio()


def ip_do_request(request: Request) -> str:
    """Atras do Traefik o IP real e o ULTIMO do X-Forwarded-For (os primeiros
    vem do cliente e podem ser forjados)."""
    xff = request.headers.get("x-forwarded-for", "")
    itens = [p.strip() for p in xff.split(",") if p.strip()]
    if itens:
        return itens[-1]
    if request.client and request.client.host:
        return request.client.host
    return "desconhecido"


limite_consulta = LimiteIP(settings.CONSULTA_LIMITE, settings.CONSULTA_JANELA_MIN * 60)


def exigir_limite(request: Request) -> None:
    if not limite_consulta.permitir(ip_do_request(request)):
        raise HTTPException(status_code=429, detail="muitas consultas, tente em alguns minutos")
