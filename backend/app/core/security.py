from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_senha(senha: str) -> str:
    return pwd_context.hash(senha)


def verificar_senha(senha: str, hash_armazenado: str) -> bool:
    if not hash_armazenado:
        return False
    try:
        return pwd_context.verify(senha, hash_armazenado)
    except ValueError:
        # hash em formato inválido (ex.: valor legado) — nunca autentica
        return False


def _criar_token(
    sub: str, tipo: str, token_use: str, expira_em: timedelta, cliente: int | None = None, via: str | None = None
) -> str:
    agora = datetime.now(timezone.utc)
    # `cliente` so sobrevive para os testes forjarem token legado do portal (agora recusado).
    payload = {
        "sub": sub,
        "tipo": tipo,            # "usuario" (equipe)
        "token_use": token_use,  # "access" ou "refresh"
        "iat": agora,
        "exp": agora + expira_em,
    }
    if cliente is not None:
        payload["cliente"] = cliente
    if via is not None:
        # Origem do login (ex.: "sso") — o /auth/refresh usa isso para nao
        # barrar por precisa_redefinir_senha quem entrou sem usar senha nenhuma.
        payload["via"] = via
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def criar_access_token(sub: str, tipo: str, cliente: int | None = None, via: str | None = None) -> str:
    return _criar_token(
        sub, tipo, "access", timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES), cliente=cliente, via=via
    )


def criar_refresh_token(sub: str, tipo: str, cliente: int | None = None, via: str | None = None) -> str:
    return _criar_token(
        sub, tipo, "refresh", timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS), cliente=cliente, via=via
    )


def decodificar_token(token: str) -> dict:
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
