"""Nucleo puro do historico de alteracoes de Cliente/Empresa (sem I/O).

Define os campos monitorados, a normalizacao e o diff. O gancho de sessao que
grava `cadastro_historico` vive fora daqui.
"""
from datetime import date, datetime
from typing import Any

from sqlalchemy import inspect as sa_inspect

# Ruido tecnico: nao entra no historico (o worker do Tiny roda a cada 10 min).
CAMPOS_IGNORADOS: frozenset[str] = frozenset({
    "id", "tiny_id", "tiny_status", "tiny_erro", "tiny_em", "created_at", "updated_at",
})


def campos_monitorados(modelo) -> list[str]:
    """Colunas do mapper (pelo nome do atributo) menos as ignoradas."""
    mapper = sa_inspect(modelo)
    return [a.key for a in mapper.column_attrs if a.key not in CAMPOS_IGNORADOS]


def normalizar(v: Any) -> Any:
    if isinstance(v, str) and not v.strip():
        return None
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def snapshot(obj) -> dict[str, Any]:
    return {c: normalizar(getattr(obj, c, None)) for c in campos_monitorados(type(obj))}


def diff(antes: dict, depois: dict) -> dict[str, list]:
    saida: dict[str, list] = {}
    for campo in list(antes) + [c for c in depois if c not in antes]:
        a = normalizar(antes.get(campo))
        d = normalizar(depois.get(campo))
        if a != d:
            saida[campo] = [a, d]
    return saida


def tipo_de(obj) -> str | None:
    from app.models.cliente import Cliente
    from app.models.empresa import Empresa
    if isinstance(obj, Cliente):
        return "cliente"
    if isinstance(obj, Empresa):
        return "empresa"
    return None
