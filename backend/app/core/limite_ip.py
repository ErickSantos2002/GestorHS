"""Limite de consultas por IP, em memoria, para os endpoints publicos de consulta.

Janela deslizante por IP. Estado por processo (cada worker conta o seu), o que
basta como freio contra varredura. A memoria e limitada: IP sem entradas
recentes e descartado e o numero de IPs rastreados tem teto.
"""
import ipaddress
import threading
import time
from collections import OrderedDict, deque
from typing import Callable

from fastapi import HTTPException, Request

from app.core.config import settings

MAX_IPS = 10_000


def _podar_fila(fila: deque, corte: float) -> None:
    while fila and fila[0] <= corte:
        fila.popleft()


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
        # LRU: o fim e o IP mais recentemente consultado.
        self._por_ip: OrderedDict[str, deque[float]] = OrderedDict()
        self._ultima_poda = relogio()
        self._lock = threading.Lock()

    def _podar(self, agora: float) -> None:
        corte = agora - self.janela_s
        for ip in list(self._por_ip):
            fila = self._por_ip[ip]
            _podar_fila(fila, corte)
            if not fila:
                del self._por_ip[ip]

    def permitir(self, ip: str) -> bool:
        with self._lock:
            agora = self._relogio()
            if agora - self._ultima_poda >= self.janela_s:
                self._podar(agora)
                self._ultima_poda = agora
            fila = self._por_ip.get(ip)
            if fila is not None:
                _podar_fila(fila, agora - self.janela_s)
                if not fila:
                    del self._por_ip[ip]
                    fila = None
            if fila is not None and len(fila) >= self.limite:
                self._por_ip.move_to_end(ip)
                return False
            if self.limite <= 0:
                return False
            if fila is None:
                while len(self._por_ip) >= self._max_ips:
                    self._por_ip.popitem(last=False)  # expulsa o menos recente
                fila = self._por_ip[ip] = deque()
            else:
                self._por_ip.move_to_end(ip)
            fila.append(agora)
            return True

    def reiniciar(self) -> None:
        with self._lock:
            self._por_ip.clear()
            self._ultima_poda = self._relogio()


def _eh_rede_confiavel(host: str | None) -> bool:
    try:
        ip = ipaddress.ip_address(host or "")
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback


def ip_do_request(request: Request) -> str:
    """O X-Forwarded-For so vale quando quem conectou e o proxy (Traefik, rede
    privada/loopback); ai o IP real e o ULTIMO item, pois os primeiros vem do
    cliente. Com par publico o cabecalho e ignorado (seria forjavel)."""
    host = request.client.host if request.client else None
    if _eh_rede_confiavel(host):
        xff = request.headers.get("x-forwarded-for", "")
        itens = [p.strip() for p in xff.split(",") if p.strip()]
        if itens:
            return itens[-1]
    return host or "desconhecido"


def chave_do_ip(ip: str) -> str:
    """IPv6 agrupa por /64 (um cliente controla o bloco inteiro); IPv4 por endereco."""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if addr.version == 6:
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return ip


limite_consulta = LimiteIP(settings.CONSULTA_LIMITE, settings.CONSULTA_JANELA_MIN * 60)


def exigir_limite(request: Request) -> None:
    if not limite_consulta.permitir(chave_do_ip(ip_do_request(request))):
        raise HTTPException(status_code=429, detail="muitas consultas, tente em alguns minutos")


limite_download = LimiteIP(settings.DOWNLOAD_LIMITE, settings.DOWNLOAD_JANELA_MIN * 60)


def exigir_limite_download(request: Request) -> None:
    if not limite_download.permitir(chave_do_ip(ip_do_request(request))):
        raise HTTPException(status_code=429, detail="muitos downloads, tente em alguns minutos")
