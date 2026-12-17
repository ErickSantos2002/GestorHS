def _hdr(client, email, senha):
    tok = client.post("/auth/login", json={"email": email, "senha": senha}).json()
    return {"Authorization": f"Bearer {tok['access_token']}"}


def _solic(db_session, cliente_portal):
    from app.models import Equipamento, EquipamentoCliente, Solicitacao
    from app.api.ordens_acoes import agora
    eq = Equipamento(descricao="Bafômetro")
    db_session.add(eq); db_session.flush()
    ec = EquipamentoCliente(cliente=cliente_portal.cliente, equipamento=eq.id, ativo=True)
    db_session.add(ec); db_session.flush()
    s = Solicitacao(cliente=cliente_portal.cliente, equipamento_cliente=ec.id, status="pendente", data_solicitacao=agora())
    db_session.add(s); db_session.commit(); db_session.refresh(s)
    return s


def test_listar_solicitacoes_interno(client, usuario_comum, cliente_portal, db_session):
    _solic(db_session, cliente_portal)
    r = client.get("/solicitacoes", headers=_hdr(client, "comum@hs.com", "senha123"))
    assert r.status_code == 200
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["cliente_nome"] == "Cliente Teste"


def test_atender_comercial(client, usuario_comercial, cliente_portal, db_session):
    s = _solic(db_session, cliente_portal)
    r = client.post(f"/solicitacoes/{s.id}/atender", headers=_hdr(client, "comercial@hs.com", "senha123"))
    assert r.status_code == 200
    assert r.json()["status"] == "atendida"
    assert r.json()["atendido_por_nome"] is not None


def test_atender_admin(client, usuario_admin, cliente_portal, db_session):
    s = _solic(db_session, cliente_portal)
    assert client.post(f"/solicitacoes/{s.id}/atender", headers=_hdr(client, "admin@hs.com", "senha123")).json()["status"] == "atendida"


def test_atender_403(client, usuario_lab, cliente_portal, db_session):
    s = _solic(db_session, cliente_portal)
    assert client.post(f"/solicitacoes/{s.id}/atender", headers=_hdr(client, "lab@hs.com", "senha123")).status_code == 403


def test_reatender_409(client, usuario_comercial, cliente_portal, db_session):
    s = _solic(db_session, cliente_portal)
    h = _hdr(client, "comercial@hs.com", "senha123")
    client.post(f"/solicitacoes/{s.id}/atender", headers=h)
    assert client.post(f"/solicitacoes/{s.id}/atender", headers=h).status_code == 409


def test_atender_404(client, usuario_comercial, db_session):
    assert client.post("/solicitacoes/99999/atender", headers=_hdr(client, "comercial@hs.com", "senha123")).status_code == 404
