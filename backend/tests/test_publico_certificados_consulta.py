import pytest

from app.core import (certificado_legado, certificado_legado_link,
                      certificado_pdf_link, certificado_venda_link)
from app.core.config import settings

URL = "https://www.healthsafety.com.br/sistema/images/assinatura.png"


@pytest.fixture(autouse=True)
def _pdf_falso(monkeypatch):
    monkeypatch.setattr("app.api.publico.html_para_pdf", lambda html: b"%PDF-x")


def _venda(db_session, os_base, html="<p>v</p>"):
    from app.models import CertificadoVenda
    cv = CertificadoVenda(equipamento_cliente=os_base["equipamento_cliente"], html=html)
    db_session.add(cv); db_session.commit(); db_session.refresh(cv)
    return cv.id


def _ordem(db_session, fases_seed, os_no_lab, **campos):
    from app.models import Ordem
    o = db_session.query(Ordem).filter(Ordem.id == os_no_lab).first()
    for k, v in campos.items():
        setattr(o, k, v)
    db_session.commit()
    return o.id


# --- certificado de venda ---
def test_venda_200(client, db_session, os_base):
    i = _venda(db_session, os_base)
    r = client.get(f"/publico/certificado-venda/{i}?t={certificado_venda_link.assinar(i)}")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert "inline" in r.headers["content-disposition"]


def test_venda_token_ruim_403(client, db_session, os_base):
    i = _venda(db_session, os_base)
    r = client.get(f"/publico/certificado-venda/{i}?t=errado")
    assert r.status_code == 403 and r.json()["detail"] == "link inválido"


def test_venda_inexistente_404(client):
    assert client.get(f"/publico/certificado-venda/9999?t={certificado_venda_link.assinar(9999)}").status_code == 404


# --- pdf enviado ---
def test_pdf_200(client, db_session, fases_seed, os_no_lab, monkeypatch):
    from fastapi.responses import Response
    monkeypatch.setattr("app.api.publico.servir_certificado",
                        lambda o: Response(b"%PDF-y", media_type="application/pdf"))
    i = _ordem(db_session, fases_seed, os_no_lab, pdf_certificado="x.pdf")
    r = client.get(f"/publico/certificado-pdf/{i}?t={certificado_pdf_link.assinar(i)}")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"


def test_pdf_token_ruim_403(client, db_session, fases_seed, os_no_lab):
    assert client.get(f"/publico/certificado-pdf/{os_no_lab}?t=errado").status_code == 403


def test_pdf_sem_arquivo_404(client, db_session, fases_seed, os_no_lab):
    i = os_no_lab
    assert client.get(f"/publico/certificado-pdf/{i}?t={certificado_pdf_link.assinar(i)}").status_code == 404


def test_pdf_ordem_inexistente_404(client):
    assert client.get(f"/publico/certificado-pdf/9999?t={certificado_pdf_link.assinar(9999)}").status_code == 404


# --- legado ---
def test_legado_200(client, db_session, fases_seed, os_no_lab):
    i = _ordem(db_session, fases_seed, os_no_lab, certificado="<p>leg</p>")
    r = client.get(f"/publico/certificado-legado/{i}?t={certificado_legado_link.assinar(i)}")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"


def test_legado_token_ruim_403(client, db_session, fases_seed, os_no_lab):
    assert client.get(f"/publico/certificado-legado/{os_no_lab}?t=errado").status_code == 403


def test_legado_sem_html_404(client, db_session, fases_seed, os_no_lab):
    i = os_no_lab
    assert client.get(f"/publico/certificado-legado/{i}?t={certificado_legado_link.assinar(i)}").status_code == 404


def test_legado_prepara_html_antes_do_pdf(client, db_session, fases_seed, os_no_lab, monkeypatch):
    visto = {}
    monkeypatch.setattr("app.api.publico.html_para_pdf", lambda h: visto.setdefault("h", h) and b"%PDF-x")
    monkeypatch.setattr(settings, "ASSINATURA_LEGADO_DATA_URI", "")
    i = _ordem(db_session, fases_seed, os_no_lab, certificado=f'<p>a</p><img src="{URL}"><p>b</p>')
    client.get(f"/publico/certificado-legado/{i}?t={certificado_legado_link.assinar(i)}")
    assert visto["h"] == "<p>a</p><p>b</p>"


def test_legado_legivel_sai_no_visual_do_atual_com_o_cabecalho_do_modelo(
        client, db_session, fases_seed, os_no_lab, monkeypatch):
    from pathlib import Path
    from app.models import CertificadoModelo, EquipamentoCliente, Ordem
    visto = {}
    monkeypatch.setattr("app.api.publico.html_para_pdf", lambda h: visto.setdefault("h", h) and b"%PDF-novo")
    html = (Path(__file__).parent / "fixtures" / "legado" / "status.html").read_text()
    i = _ordem(db_session, fases_seed, os_no_lab, certificado=html)
    ec = db_session.get(EquipamentoCliente, db_session.get(Ordem, i).equipamento_cliente)
    db_session.add(CertificadoModelo(equipamento=ec.equipamento, tipo="C",
                                     texto="<b>EPS-LAB-002</b> <b>T&iacute;tulo : Certificado X</b>"))
    db_session.commit()
    r = client.get(f"/publico/certificado-legado/{i}?t={certificado_legado_link.assinar(i)}")
    assert r.status_code == 200 and r.content == b"%PDF-novo"
    assert "<strong>EPS-LAB-002</strong>" in visto["h"] and "Título : Certificado X" in visto["h"]
    assert f"Ordem Serviço: {i}" in visto["h"] and "SERIE0001" in visto["h"]


# --- preparar_html ---
def test_preparar_substitui_src(monkeypatch):
    monkeypatch.setattr(settings, "ASSINATURA_LEGADO_DATA_URI", "data:image/png;base64,AAA")
    html = f'<p>x</p><img width="9" src="{URL}" alt="a">'
    assert certificado_legado.preparar_html(html) == '<p>x</p><img width="9" src="data:image/png;base64,AAA" alt="a">'


def test_preparar_remove_img_sem_data_uri(monkeypatch):
    monkeypatch.setattr(settings, "ASSINATURA_LEGADO_DATA_URI", "")
    html = f"<p>x</p><img src='{URL}'/><p>y</p>"
    assert certificado_legado.preparar_html(html) == "<p>x</p><p>y</p>"


@pytest.mark.parametrize("url", [
    "http://www.healthsafety.com.br/sistema/images/assinatura.png",
    "https://healthsafety.com.br/sistema/images/assinatura.png",
    "http://healthsafety.com.br/sistema/images/assinatura.png",
])
def test_preparar_variantes(monkeypatch, url):
    monkeypatch.setattr(settings, "ASSINATURA_LEGADO_DATA_URI", "")
    assert certificado_legado.preparar_html(f'<b>1</b><img src="{url}"><b>2</b>') == "<b>1</b><b>2</b>"


def test_preparar_preserva_outras_imagens(monkeypatch):
    monkeypatch.setattr(settings, "ASSINATURA_LEGADO_DATA_URI", "")
    html = '<img src="https://healthsafety.com.br/outra.png"><p>z</p>'
    assert certificado_legado.preparar_html(html) == html


def test_preparar_sem_a_url_volta_identico(monkeypatch):
    monkeypatch.setattr(settings, "ASSINATURA_LEGADO_DATA_URI", "data:x")
    assert certificado_legado.preparar_html("<p>nada</p>") == "<p>nada</p>"


# --- ?baixar=1: download em vez de abrir no navegador ---
def test_venda_baixar_vira_attachment(client, db_session, os_base):
    i = _venda(db_session, os_base)
    r = client.get(f"/publico/certificado-venda/{i}?t={certificado_venda_link.assinar(i)}&baixar=1")
    assert r.headers["content-disposition"].startswith("attachment;")
    assert 'filename="certificado-venda-' in r.headers["content-disposition"]


def test_legado_baixar_vira_attachment(client, db_session, fases_seed, os_no_lab):
    i = _ordem(db_session, fases_seed, os_no_lab, certificado="<p>leg</p>")
    r = client.get(f"/publico/certificado-legado/{i}?t={certificado_legado_link.assinar(i)}&baixar=1")
    assert r.headers["content-disposition"].startswith("attachment;")


def test_pdf_enviado_baixar_vira_attachment(client, db_session, fases_seed, os_no_lab, monkeypatch):
    from fastapi.responses import Response
    monkeypatch.setattr("app.api.publico.servir_certificado",
                        lambda o: Response(b"%PDF-y", media_type="application/pdf"))
    i = _ordem(db_session, fases_seed, os_no_lab, pdf_certificado="x.pdf")
    r = client.get(f"/publico/certificado-pdf/{i}?t={certificado_pdf_link.assinar(i)}&baixar=1")
    assert r.headers["content-disposition"] == f'attachment; filename="certificado-{i}.pdf"'


def test_pdf_enviado_redirect_nao_ganha_attachment(client, db_session, fases_seed, os_no_lab, monkeypatch):
    from fastapi.responses import RedirectResponse
    monkeypatch.setattr("app.api.publico.servir_certificado", lambda o: RedirectResponse("http://x/a.pdf"))
    i = _ordem(db_session, fases_seed, os_no_lab, pdf_certificado="http://x/a.pdf")
    r = client.get(f"/publico/certificado-pdf/{i}?t={certificado_pdf_link.assinar(i)}&baixar=1",
                   follow_redirects=False)
    assert r.status_code in (302, 307) and "content-disposition" not in r.headers


def test_sem_baixar_continua_inline(client, db_session, os_base):
    i = _venda(db_session, os_base)
    r = client.get(f"/publico/certificado-venda/{i}?t={certificado_venda_link.assinar(i)}")
    assert r.headers["content-disposition"].startswith("inline;")
