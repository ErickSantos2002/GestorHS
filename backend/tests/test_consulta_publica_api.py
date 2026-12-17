from datetime import date, datetime, timezone

import pytest

from app.core.config import settings
from app.core.limite_ip import limite_consulta
from app.models import (
    CertificadoGeral, CertificadoVenda, Cliente, Equipamento, EquipamentoCliente, Ordem, OSCertificado,
)

CNPJ = "11222333000181"


@pytest.fixture(autouse=True)
def _base(monkeypatch):
    monkeypatch.setattr(settings, "CERT_PUBLIC_BASE_URL", "https://api.exemplo.com/")
    limite_consulta.reiniciar()
    yield
    limite_consulta.reiniciar()


def _cliente(db, cgc=CNPJ, cpf=None, nome="Acme"):
    c = Cliente(nome=nome, cgc=cgc, cpf=cpf)
    db.add(c); db.flush()
    return c


def _aparelho(db, cli, serie="ABC", ativo=True, prox=None, patrimonio="P1"):
    eq = db.query(Equipamento).first() or Equipamento(descricao="Bafômetro")
    db.add(eq); db.flush()
    a = EquipamentoCliente(cliente=cli.id, equipamento=eq.id, serie=serie, patrimonio=patrimonio,
                           ativo=ativo, prox_calibragem=prox)
    db.add(a); db.flush()
    return a


def _os(db, cli, ec, fase, cert="C", **kw):
    o = Ordem(cliente=cli.id, equipamento_cliente=ec.id, fase=fase, tipo_servico="C", situacao="F", **kw)
    db.add(o); db.flush()
    if cert:
        db.add(OSCertificado(os=o.id, tipo=cert, html="<html/>"))
    db.flush()
    return o


def test_cnpj_invalido_422(client):
    assert client.get("/publico/consulta/cnpj/123").status_code == 422


def test_cpf_422_com_mensagem(client):
    r = client.get("/publico/consulta/cnpj/52998224725")
    assert r.status_code == 422
    assert r.json()["detail"] == "consulta por CPF não disponível, fale com o Suporte"


def test_inexistente_404(client):
    r = client.get(f"/publico/consulta/cnpj/{CNPJ}")
    assert r.status_code == 404
    assert r.json()["detail"] == "nenhum cliente com este CNPJ"


def test_com_mascara_encontra(client, db_session):
    c = _cliente(db_session); _aparelho(db_session, c); db_session.commit()
    r = client.get("/publico/consulta/cnpj/11.222.333/0001-81")
    assert r.status_code == 200
    j = r.json()
    assert j["nome"] == "Acme" and j["cnpj"] == CNPJ
    assert j["resumo"] == {"em_dia": 0, "vencendo": 0, "vencido": 0, "sem_data": 1}


def test_dois_cadastros_juntam_frotas(client, db_session):
    a = _cliente(db_session, nome="Primeiro"); b = _cliente(db_session, nome="Segundo")
    _aparelho(db_session, a, serie="S1"); _aparelho(db_session, b, serie="S2"); db_session.commit()
    j = client.get(f"/publico/consulta/cnpj/{CNPJ}").json()
    assert j["nome"] == "Primeiro"
    assert sorted(x["serie"] for x in j["aparelhos"]) == ["S1", "S2"]


def test_inativo_fora_e_sem_certificado_lista_vazia(client, db_session):
    c = _cliente(db_session)
    _aparelho(db_session, c, serie="ATIVO"); _aparelho(db_session, c, serie="INATIVO", ativo=False)
    db_session.commit()
    ap = client.get(f"/publico/consulta/cnpj/{CNPJ}").json()["aparelhos"]
    assert [x["serie"] for x in ap] == ["ATIVO"]
    assert ap[0]["certificados"] == []
    assert ap[0]["patrimonio"] == "P1"


def test_fases_visiveis(client, db_session, fases_seed):
    c = _cliente(db_session)
    a5 = _aparelho(db_session, c, serie="F5"); a9 = _aparelho(db_session, c, serie="F9")
    a8 = _aparelho(db_session, c, serie="F8")
    _os(db_session, c, a5, 5); _os(db_session, c, a9, 9)
    _os(db_session, c, a8, 8, calib_cert="N-1", data_calibracao=datetime(2026, 3, 1, tzinfo=timezone.utc))
    db_session.commit()
    por = {x["serie"]: x for x in client.get(f"/publico/consulta/cnpj/{CNPJ}").json()["aparelhos"]}
    assert por["F5"]["certificados"] == [] and por["F9"]["certificados"] == []
    cert = por["F8"]["certificados"]
    assert len(cert) == 1
    assert cert[0]["tipo"] == "calibracao" and cert[0]["numero"] == "N-1" and cert[0]["data"] == "2026-03-01"
    assert cert[0]["url"].startswith("https://api.exemplo.com/publico/certificado/")


def test_legado_e_os_certificados_na_mesma_os_so_um(client, db_session, fases_seed):
    c = _cliente(db_session); a = _aparelho(db_session, c)
    _os(db_session, c, a, 8, certificado="<html>legado</html>")
    a2 = _aparelho(db_session, c, serie="SOLO")
    _os(db_session, c, a2, 8, cert=None, certificado="<html>legado</html>")
    db_session.commit()
    por = {x["serie"]: x for x in client.get(f"/publico/consulta/cnpj/{CNPJ}").json()["aparelhos"]}
    assert len(por["ABC"]["certificados"]) == 1
    assert "/publico/certificado/" in por["ABC"]["certificados"][0]["url"]
    assert len(por["SOLO"]["certificados"]) == 1
    assert "/publico/certificado-legado/" in por["SOLO"]["certificados"][0]["url"]


def test_pdf_venda_e_ordenacao(client, db_session, fases_seed):
    c = _cliente(db_session); a = _aparelho(db_session, c)
    _os(db_session, c, a, 10, cert="M", data_calibracao=datetime(2026, 1, 1, tzinfo=timezone.utc))
    _os(db_session, c, a, 8, cert=None, pdf_certificado="x.pdf", data_calibracao=datetime(2025, 1, 1, tzinfo=timezone.utc))
    db_session.add(CertificadoVenda(equipamento_cliente=a.id, html="<html/>", calib_cert="V-1",
                                    data_calibracao=date(2024, 1, 1)))
    db_session.commit()
    cert = client.get(f"/publico/consulta/cnpj/{CNPJ}").json()["aparelhos"][0]["certificados"]
    assert [x["tipo"] for x in cert] == ["manutencao", "calibracao", "venda"]
    assert "certificado-pdf" in cert[1]["url"] and "certificado-venda" in cert[2]["url"]
    assert cert[2]["numero"] == "V-1"


def test_dono_com_cpf_url_nula(client, db_session, fases_seed):
    c = _cliente(db_session, cgc=CNPJ, cpf="52998224725")  # tem os dois: segue com url
    ac = _aparelho(db_session, c, serie="AMBOS")
    _os(db_session, c, ac, 8)
    d = _cliente(db_session, cgc=None, cpf="52998224725", nome="PF")
    a = _aparelho(db_session, d, serie="PF1")
    _os(db_session, d, a, 8)
    db_session.commit()
    r = client.get("/publico/consulta/serie/PF1").json()["aparelhos"][0]
    assert len(r["certificados"]) == 1 and r["certificados"][0]["url"] is None
    ambos = client.get("/publico/consulta/serie/AMBOS").json()["aparelhos"][0]
    assert ambos["certificados"][0]["url"] is not None


def test_sem_base_url_url_nula(client, db_session, fases_seed, monkeypatch):
    monkeypatch.setattr(settings, "CERT_PUBLIC_BASE_URL", "")
    c = _cliente(db_session); a = _aparelho(db_session, c); _os(db_session, c, a, 8); db_session.commit()
    cert = client.get(f"/publico/consulta/cnpj/{CNPJ}").json()["aparelhos"][0]["certificados"]
    assert cert[0]["url"] is None


def test_serie_trim_e_caixa(client, db_session):
    c = _cliente(db_session); _aparelho(db_session, c, serie="abc "); db_session.commit()
    r = client.get("/publico/consulta/serie/%20ABC%20")
    assert r.status_code == 200 and len(r.json()["aparelhos"]) == 1


def test_serie_inexistente_404_e_vazia_422(client):
    assert client.get("/publico/consulta/serie/NADA").status_code == 404
    assert client.get("/publico/consulta/serie/%20").status_code == 422


def test_serie_dois_donos_sem_dados_do_dono(client, db_session):
    a = _cliente(db_session, nome="Dono Secreto A"); b = _cliente(db_session, cgc="45997418000153", nome="Dono Secreto B")
    _aparelho(db_session, a, serie="DUP", patrimonio="PAT-A"); _aparelho(db_session, b, serie="DUP", patrimonio="PAT-B")
    db_session.commit()
    r = client.get("/publico/consulta/serie/dup")
    j = r.json()
    assert len(j["aparelhos"]) == 2
    assert all(x["patrimonio"] is None for x in j["aparelhos"])
    for proibido in ("Dono Secreto", CNPJ, "45997418000153", "PAT-A", "PAT-B"):
        assert proibido not in r.text


def test_limite_429_so_em_cnpj_e_serie(client, db_session):
    for _ in range(settings.CONSULTA_LIMITE):
        assert client.get("/publico/consulta/serie/NADA").status_code == 404
    assert client.get("/publico/consulta/serie/NADA").status_code == 429
    assert client.get(f"/publico/consulta/cnpj/{CNPJ}").status_code == 429
    assert client.get("/publico/consulta/gerais").status_code == 200


def test_gerais(client, db_session):
    db_session.add(CertificadoGeral(nome="Gás 2026", arquivo="a.pdf",
                                    data_upload=datetime(2026, 5, 2, tzinfo=timezone.utc)))
    db_session.commit()
    j = client.get("/publico/consulta/gerais").json()
    assert j[0]["nome"] == "Gás 2026" and j[0]["data"] == "2026-05-02"
    assert j[0]["url"].startswith("https://api.exemplo.com/publico/certificado-geral/")


def test_serie_com_nul_422(client):
    assert client.get("/publico/consulta/serie/%00").status_code == 422


def test_serie_com_barra_chega_ao_handler(client, db_session):
    c = _cliente(db_session); _aparelho(db_session, c, serie="A/1"); db_session.commit()
    assert client.get("/publico/consulta/serie/A/1").status_code == 200


def test_pdf_upload_some_quando_ha_os_certificados_c(client, db_session, fases_seed):
    c = _cliente(db_session); a = _aparelho(db_session, c)
    _os(db_session, c, a, 8, pdf_certificado="x.pdf")
    db_session.commit()
    cert = client.get(f"/publico/consulta/cnpj/{CNPJ}").json()["aparelhos"][0]["certificados"]
    assert len(cert) == 1 and "/publico/certificado/" in cert[0]["url"]


def test_data_no_fuso_de_sp():
    from app.api.consulta_publica import _dia
    assert _dia(datetime(2026, 3, 10, 1, 30, tzinfo=timezone.utc)) == date(2026, 3, 9)
    assert _dia(datetime(2026, 3, 10, 1, 30)) == date(2026, 3, 10)  # ingenuo passa direto
    assert _dia(date(2026, 3, 10)) == date(2026, 3, 10)
    assert _dia(None) is None


def test_cpf_guardado_em_cgc_url_nula(client, db_session, fases_seed):
    for cgc, serie in (("52998224725", "CPF11"), ("529.982.247-25", "CPFMASC"), ("5299822472", "CPF10")):
        c = _cliente(db_session, cgc=cgc, nome=f"PF{serie}")
        a = _aparelho(db_session, c, serie=serie)
        _os(db_session, c, a, 8)
    ok = _cliente(db_session, cgc="11.222.333/0001-81", nome="PJ")
    _os(db_session, ok, _aparelho(db_session, ok, serie="PJ1"), 8)
    db_session.commit()
    for serie in ("CPF11", "CPFMASC", "CPF10"):
        r = client.get(f"/publico/consulta/serie/{serie}").json()["aparelhos"][0]
        assert len(r["certificados"]) == 1 and r["certificados"][0]["url"] is None
    r = client.get("/publico/consulta/serie/PJ1").json()["aparelhos"][0]
    assert r["certificados"][0]["url"] is not None


def test_manutencao_usa_data_do_servico(client, db_session, fases_seed):
    from app.models import Manutencao
    c = _cliente(db_session); a = _aparelho(db_session, c)
    o = _os(db_session, c, a, 8, cert="M", data_calibracao=datetime(2026, 1, 1, tzinfo=timezone.utc))
    db_session.add(Manutencao(os=o.id, data_manutencao=date(2026, 3, 5)))
    o2 = _os(db_session, c, a, 8, cert="M", data_calibracao=datetime(2026, 2, 2, tzinfo=timezone.utc))
    db_session.commit()
    datas = sorted(x["data"] for x in client.get(f"/publico/consulta/cnpj/{CNPJ}").json()["aparelhos"][0]["certificados"])
    assert datas == ["2026-02-02", "2026-03-05"]  # a sem registro cai na data da OS


def test_status_usa_dia_de_sao_paulo(client, db_session, monkeypatch):
    from app.api import consulta_publica
    monkeypatch.setattr(consulta_publica, "_hoje", lambda: date(2026, 6, 1))
    c = _cliente(db_session); _aparelho(db_session, c, prox=date(2026, 5, 31)); db_session.commit()
    assert client.get(f"/publico/consulta/cnpj/{CNPJ}").json()["aparelhos"][0]["status"] == "vencido"
    monkeypatch.setattr(consulta_publica, "_hoje", lambda: date(2026, 5, 1))
    assert client.get(f"/publico/consulta/cnpj/{CNPJ}").json()["aparelhos"][0]["status"] != "vencido"


def test_hoje_e_dia_de_sao_paulo():
    from app.api import consulta_publica
    assert consulta_publica._hoje() == datetime.now(consulta_publica.FUSO_SP).date()
