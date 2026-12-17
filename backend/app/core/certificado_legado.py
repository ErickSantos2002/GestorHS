"""Preparo do HTML dos certificados legados (puro, sem I/O).

O HTML legado aponta a assinatura para uma URL do site antigo, que nao existe mais
(quadro quebrado no PDF). Com `ASSINATURA_LEGADO_DATA_URI` preenchido o `src` e trocado
por ele; vazio, a tag `<img>` inteira e removida.
"""
import re

from app.core.config import settings

_URL = r"https?://(?:www\.)?healthsafety\.com\.br/sistema/images/assinatura\.png"
_IMG = re.compile(rf"""<img\b[^>]*\bsrc\s*=\s*(["']){_URL}\1[^>]*>""", re.IGNORECASE)
_SRC = re.compile(rf"""(\bsrc\s*=\s*)(["']){_URL}\2""", re.IGNORECASE)


def preparar_html(html: str) -> str:
    data_uri = settings.ASSINATURA_LEGADO_DATA_URI
    if not data_uri:
        return _IMG.sub("", html)

    def _troca(m: re.Match) -> str:
        return _SRC.sub(lambda s: f"{s.group(1)}{s.group(2)}{data_uri}{s.group(2)}", m.group(0))

    return _IMG.sub(_troca, html)


def renderizar(html: str, *, codigo: str = "", titulo: str = "", ordem: int | None = None) -> str:
    """O certificado legado no visual do atual; se nao der para ler, o formato antigo.
    `codigo`/`titulo` vem do modelo atual do aparelho (`cabecalho_do_modelo`)."""
    from app.core.certificado_legado_layout import extrair, montar

    dados = extrair(html)
    if dados is None:
        return preparar_html(html)
    return montar(dados, settings.ASSINATURA_LEGADO_DATA_URI or "", codigo=codigo, titulo=titulo, ordem=ordem)
