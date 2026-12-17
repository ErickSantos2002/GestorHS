"""Link publico assinado para download do certificado legado da OS (sem login)."""
from app.core import assinatura
from app.core.config import settings


def _mensagem(id: int) -> str:
    return f"certleg:{id}"


def assinar(id: int) -> str:
    return assinatura.assinar(_mensagem(id))


def verificar(id: int, token: str | None) -> bool:
    return assinatura.verificar(_mensagem(id), token)


def link(ordem_id: int) -> str | None:
    base = settings.CERT_PUBLIC_BASE_URL
    if not base:
        return None
    return f"{base.rstrip('/')}/publico/certificado-legado/{ordem_id}?t={assinar(ordem_id)}"
