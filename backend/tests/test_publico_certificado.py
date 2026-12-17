from app.core import certificado_link as cl


def _os_com_cert(db_session, fases_seed):
    from app.models import Cliente, Equipamento, EquipamentoCliente, Ordem, OSCertificado
    cli = Cliente(nome="Cliente Pub")
    eq = Equipamento(descricao="Bafômetro")
    db_session.add_all([cli, eq]); db_session.flush()
    ec = EquipamentoCliente(cliente=cli.id, equipamento=eq.id, serie="SER-PUB", patrimonio="PAT-PUB")
    db_session.add(ec); db_session.flush()
    o = Ordem(cliente=cli.id, equipamento_cliente=ec.id, fase=8, tipo_servico="C", situacao="F")
    db_session.add(o); db_session.flush()
    db_session.add(OSCertificado(os=o.id, tipo="C", html="<html>cert</html>"))
    db_session.commit()
    return o.id


def test_download_ok_com_token_valido(client, db_session, fases_seed, monkeypatch):
    from app.api import publico
    monkeypatch.setattr(publico, "html_para_pdf", lambda html: b"%PDF-fake")
    oid = _os_com_cert(db_session, fases_seed)
    tok = cl.assinar(oid, "C")
    r = client.get(f"/publico/certificado/{oid}/calibracao?t={tok}")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content == b"%PDF-fake"


def test_403_token_errado(client, db_session, fases_seed):
    oid = _os_com_cert(db_session, fases_seed)
    r = client.get(f"/publico/certificado/{oid}/calibracao?t=errado")
    assert r.status_code == 403


def test_404_tipo_invalido(client, db_session, fases_seed):
    oid = _os_com_cert(db_session, fases_seed)
    tok = cl.assinar(oid, "C")
    r = client.get(f"/publico/certificado/{oid}/xpto?t={tok}")
    assert r.status_code == 404


def test_404_certificado_inexistente(client, db_session, fases_seed):
    from app.models import Cliente, Equipamento, EquipamentoCliente, Ordem
    cli = Cliente(nome="Cliente Pub")
    eq = Equipamento(descricao="Bafômetro")
    db_session.add_all([cli, eq]); db_session.flush()
    ec = EquipamentoCliente(cliente=cli.id, equipamento=eq.id, serie="SER-PUB2", patrimonio="PAT-PUB2")
    db_session.add(ec); db_session.flush()
    o = Ordem(cliente=cli.id, equipamento_cliente=ec.id, fase=8, tipo_servico="C", situacao="F")
    db_session.add(o); db_session.commit()
    tok = cl.assinar(o.id, "M")
    r = client.get(f"/publico/certificado/{o.id}/manutencao?t={tok}")
    assert r.status_code == 404


def test_nao_exige_login(client, db_session, fases_seed, monkeypatch):
    from app.api import publico
    monkeypatch.setattr(publico, "html_para_pdf", lambda html: b"%PDF-fake")
    oid = _os_com_cert(db_session, fases_seed)
    tok = cl.assinar(oid, "C")
    # sem header Authorization
    assert client.get(f"/publico/certificado/{oid}/calibracao?t={tok}").status_code == 200


def test_download_traz_cache_control(client, db_session, fases_seed, monkeypatch):
    from app.api import publico
    monkeypatch.setattr(publico, "html_para_pdf", lambda html: b"%PDF-fake")
    oid = _os_com_cert(db_session, fases_seed)
    r = client.get(f"/publico/certificado/{oid}/calibracao?t={cl.assinar(oid, 'C')}")
    assert r.headers["cache-control"] == "private, max-age=3600"


def test_503_quando_nao_ha_vaga_de_render(client, db_session, fases_seed, monkeypatch):
    import threading
    from app.api import publico
    monkeypatch.setattr(publico, "html_para_pdf", lambda html: b"%PDF-fake")
    monkeypatch.setattr(publico, "_RENDERS", threading.BoundedSemaphore(1))
    monkeypatch.setattr(publico, "_ESPERA_RENDER_S", 0.01)
    publico._RENDERS.acquire()
    oid = _os_com_cert(db_session, fases_seed)
    r = client.get(f"/publico/certificado/{oid}/calibracao?t={cl.assinar(oid, 'C')}")
    assert r.status_code == 503
    assert r.json()["detail"] == "muitos pedidos de certificado ao mesmo tempo, tente novamente em instantes"
    publico._RENDERS.release()
    r = client.get(f"/publico/certificado/{oid}/calibracao?t={cl.assinar(oid, 'C')}")
    assert r.status_code == 200


def test_vaga_liberada_quando_render_falha(client, db_session, fases_seed, monkeypatch):
    import threading
    from app.api import publico

    def quebra(html):
        raise RuntimeError("chromium")
    monkeypatch.setattr(publico, "html_para_pdf", quebra)
    sem = threading.BoundedSemaphore(1)
    monkeypatch.setattr(publico, "_RENDERS", sem)
    oid = _os_com_cert(db_session, fases_seed)
    r = client.get(f"/publico/certificado/{oid}/calibracao?t={cl.assinar(oid, 'C')}")
    assert r.status_code == 500
    assert sem.acquire(blocking=False)


def test_61o_download_do_mesmo_ip_leva_429(client, db_session, fases_seed, monkeypatch):
    from app.api import publico
    monkeypatch.setattr(publico, "html_para_pdf", lambda html: b"%PDF-fake")
    oid = _os_com_cert(db_session, fases_seed)
    url = f"/publico/certificado/{oid}/calibracao?t={cl.assinar(oid, 'C')}"
    for _ in range(60):
        assert client.get(url).status_code == 200
    r = client.get(url)
    assert r.status_code == 429
    assert r.json()["detail"] == "muitos downloads, tente em alguns minutos"
    assert client.get("/publico/certificado-geral/1?t=x").status_code == 429


def test_certificado_pdf_redirect_sem_cache_control(client, db_session, fases_seed):
    from app.core import certificado_pdf_link
    from app.models import Ordem
    oid = _os_com_cert(db_session, fases_seed)
    db_session.query(Ordem).filter(Ordem.id == oid).update({"pdf_certificado": "https://x.exemplo/a.pdf"})
    db_session.commit()
    r = client.get(f"/publico/certificado-pdf/{oid}?t={certificado_pdf_link.assinar(oid)}", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert "cache-control" not in r.headers


def test_baixar_vira_attachment(client, db_session, fases_seed, monkeypatch):
    from app.api import publico
    monkeypatch.setattr(publico, "html_para_pdf", lambda html: b"%PDF-fake")
    oid = _os_com_cert(db_session, fases_seed)
    r = client.get(f"/publico/certificado/{oid}/calibracao?t={cl.assinar(oid, 'C')}&baixar=1")
    assert r.headers["content-disposition"] == f'attachment; filename="certificado-{oid}-calibracao.pdf"'
