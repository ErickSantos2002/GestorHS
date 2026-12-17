import pytest

from app.core import (
    certificado_legado_link as leg,
    certificado_link,
    certificado_pdf_link as pdf,
    certificado_venda_link as cv,
)
from app.core.config import settings

MODULOS = [cv, pdf, leg]


@pytest.fixture(autouse=True)
def _base(monkeypatch):
    monkeypatch.setattr(settings, "CERT_PUBLIC_BASE_URL", "https://api.exemplo.com/")


@pytest.mark.parametrize("mod", MODULOS)
def test_assina_e_verifica(mod):
    token = mod.assinar(5)
    assert mod.verificar(5, token)
    assert not mod.verificar(6, token)
    assert not mod.verificar(5, None)


@pytest.mark.parametrize("mod", MODULOS)
def test_token_adulterado_recusa(mod):
    token = mod.assinar(5)
    ruim = token[:-1] + ("A" if token[-1] != "A" else "B")
    assert not mod.verificar(5, ruim)


def test_mensagens_nao_colidem():
    t = pdf.assinar(5)
    assert not leg.verificar(5, t)
    assert not cv.verificar(5, t)
    assert not certificado_link.verificar(5, "C", t)
    assert not pdf.verificar(5, leg.assinar(5))
    assert not pdf.verificar(5, cv.assinar(5))
    assert not pdf.verificar(5, certificado_link.assinar(5, "C"))


def test_links_com_base():
    assert cv.link(7).startswith("https://api.exemplo.com/publico/certificado-venda/7?t=")
    assert pdf.link(7).startswith("https://api.exemplo.com/publico/certificado-pdf/7?t=")
    assert leg.link(7).startswith("https://api.exemplo.com/publico/certificado-legado/7?t=")


@pytest.mark.parametrize("mod", MODULOS)
def test_link_nulo_sem_base(mod, monkeypatch):
    monkeypatch.setattr(settings, "CERT_PUBLIC_BASE_URL", "")
    assert mod.link(5) is None
