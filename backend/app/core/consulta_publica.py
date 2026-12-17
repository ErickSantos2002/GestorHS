"""Núcleo puro da consulta pública de certificados (sem I/O)."""

from dataclasses import dataclass
import unicodedata
from datetime import date

from app.core.os_workflow import (
    FASE_FINALIZADA,
    FASE_FINANCEIRO,
    FASE_POSVENDAS,
    FASE_PREPARANDO,
)

MSG_CPF = "consulta por CPF não disponível, fale com o Suporte"
MSG_CNPJ = "CNPJ inválido"
MSG_SERIE = "informe o número de série"
MSG_SERIE_INVALIDA = "número de série inválido"
MAX_SERIE = 50
FASES_VISIVEIS = frozenset({FASE_POSVENDAS, FASE_FINANCEIRO, FASE_PREPARANDO, FASE_FINALIZADA})


class DocumentoInvalido(ValueError):
    def __init__(self, mensagem: str):
        super().__init__(mensagem)
        self.mensagem = mensagem


def _dv(digitos: str, pesos: list[int]) -> int:
    resto = sum(int(d) * p for d, p in zip(digitos, pesos)) % 11
    return 0 if resto < 2 else 11 - resto


def validar_cnpj(texto: str) -> str:
    """Devolve os 14 dígitos do CNPJ ou levanta DocumentoInvalido."""
    digitos = "".join(c for c in (texto or "") if c.isascii() and c.isdigit())
    if len(digitos) == 11:
        raise DocumentoInvalido(MSG_CPF)
    if len(digitos) != 14 or digitos == digitos[0] * 14:
        raise DocumentoInvalido(MSG_CNPJ)
    p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    p2 = [6] + p1
    if _dv(digitos[:12], p1) != int(digitos[12]) or _dv(digitos[:13], p2) != int(digitos[13]):
        raise DocumentoInvalido(MSG_CNPJ)
    return digitos


def normalizar_serie(texto: str) -> str:
    serie = (texto or "").strip().upper()
    if not serie:
        raise DocumentoInvalido(MSG_SERIE)
    if len(serie) > MAX_SERIE or any(unicodedata.category(c) == "Cc" for c in serie):
        raise DocumentoInvalido(MSG_SERIE_INVALIDA)
    return serie


@dataclass
class CertItem:
    tipo: str  # 'calibracao' | 'manutencao' | 'venda'
    data: date | None
    numero: str | None
    url: str | None


def os_visivel(fase: int | None) -> bool:
    """Lista explícita (deny-by-default): só da pós-vendas em diante, sem cancelada."""
    return fase in FASES_VISIVEIS


def ordenar(certs: list[CertItem]) -> list[CertItem]:
    com_data = sorted((c for c in certs if c.data is not None), key=lambda c: c.data, reverse=True)
    return com_data + [c for c in certs if c.data is None]
