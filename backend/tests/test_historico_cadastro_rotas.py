"""Rotas declaram quem e por onde: a origem do historico do cadastro."""
from app.core import proposta_servico as ps
from app.models import Cliente, Empresa, Proposta
from app.models.cadastro_historico import CadastroHistorico

CNPJ_MATRIZ = "08857492000148"
CNPJ_FILIAL = "36312056000552"
CNPJ_NOVA = "11222333000181"


def _linhas(db, tipo="cliente", acao=None):
    q = db.query(CadastroHistorico).filter(CadastroHistorico.tipo == tipo)
    if acao:
        q = q.filter(CadastroHistorico.acao == acao)
    return q.order_by(CadastroHistorico.id).all()


def _cliente(db, **kw):
    c = Cliente(nome=kw.pop("nome", "ACME"), cgc=kw.pop("cgc", CNPJ_MATRIZ), **kw)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def _dest(tipo, **kw):
    base = {"tipo": tipo, "nome": "ACME", "email": "novo@acme.com", "telefone": "8130001111",
            "endereco": "Rua Nova", "municipio": "Recife", "estado": "PE"}
    base.update(kw)
    return base


def test_patch_cliente_registra_tela(client_admin, usuario_admin, db_session):
    c = _cliente(db_session, endereco="Av A")
    db_session.query(CadastroHistorico).delete()
    db_session.commit()
    r = client_admin.patch(f"/clientes/{c.id}", json={"endereco": "Av B"})
    assert r.status_code == 200
    (h,) = _linhas(db_session, acao="alterado")
    assert h.origem == "Tela de Clientes"
    assert h.usuario == usuario_admin.id
    assert h.alteracoes["endereco"][1] == "Av B"


def test_put_empresa_registra_tela(client_admin, db_session):
    emp = Empresa(nome="Filial", cgc=CNPJ_FILIAL, cep="50000000")
    db_session.add(emp)
    db_session.commit()
    r = client_admin.put(f"/empresas/{emp.id}",
                         json={"documento": CNPJ_FILIAL, "nome": "Filial", "cep": "29168000"})
    assert r.status_code == 200, r.text
    alt = _linhas(db_session, "empresa", "alterado")
    assert len(alt) == 1
    assert alt[0].origem == "Tela de Empresas"
    assert "cep" in alt[0].alteracoes


def test_proposta_cliente_registra_numero(client_admin, db_session):
    c = _cliente(db_session)
    r = client_admin.post("/propostas", json={"destinatario": _dest("cliente", id=c.id, endereco="Rua Nova"), "itens": []})
    assert r.status_code == 201, r.text
    alt = _linhas(db_session, acao="alterado")
    assert len(alt) == 1
    assert alt[0].origem == f"Proposta {r.json()['numero']}"
    assert alt[0].alteracoes["endereco"][1] == "Rua Nova"


def test_proposta_empresa_existente(client_admin, db_session):
    c = _cliente(db_session)
    emp = Empresa(nome="Filial", cgc=CNPJ_FILIAL, cliente=c.id)
    db_session.add(emp)
    db_session.commit()
    r = client_admin.post("/propostas", json={
        "destinatario": _dest("empresa", id=emp.id, nome="Filial Norte", matriz=c.id), "itens": []})
    assert r.status_code == 201, r.text
    alt = _linhas(db_session, "empresa", "alterado")
    assert len(alt) == 1
    assert alt[0].origem == f"Proposta {r.json()['numero']}"


def test_proposta_nova_empresa_gera_criado(client_admin, db_session):
    c = _cliente(db_session)
    r = client_admin.post("/propostas", json={
        "destinatario": _dest("nova_empresa", documento=CNPJ_NOVA, matriz=c.id, nome="Filial Nova"),
        "itens": []})
    assert r.status_code == 201, r.text
    (h,) = _linhas(db_session, "empresa", "criado")
    assert h.cadastro_id == r.json()["empresa"]
    assert h.origem == f"Proposta {r.json()['numero']}"


def test_duplicar_nao_gera_alterado(client_admin, db_session):
    c = _cliente(db_session)
    r = client_admin.post("/propostas", json={"destinatario": _dest("cliente", id=c.id), "itens": []})
    assert r.status_code == 201
    antes = db_session.query(CadastroHistorico).count()
    r2 = client_admin.post(f"/propostas/{r.json()['id']}/duplicar")
    assert r2.status_code == 201, r2.text
    assert db_session.query(CadastroHistorico).count() == antes


def test_proposta_retry_origem_final(client_admin, db_session, monkeypatch):
    c = _cliente(db_session)
    db_session.add(Proposta(numero=500, vendedor="x"))
    db_session.commit()
    sequencia = iter([500, 501])
    monkeypatch.setattr(ps, "proximo_numero", lambda db: next(sequencia))
    r = client_admin.post("/propostas", json={"destinatario": _dest("cliente", id=c.id), "itens": []})
    assert r.status_code == 201, r.text
    assert r.json()["numero"] == 501
    alt = _linhas(db_session, acao="alterado")
    assert len(alt) == 1
    assert alt[0].origem == "Proposta 501"


def test_delete_cliente_registra_excluido(client_admin, db_session):
    c = _cliente(db_session)
    r = client_admin.delete(f"/clientes/{c.id}")
    assert r.status_code == 204
    (h,) = _linhas(db_session, acao="excluido")
    assert h.cadastro_id == c.id
    assert h.origem == "Tela de Clientes"


def test_get_historico_ordem_desc(client_admin, db_session):
    c = _cliente(db_session)
    assert client_admin.patch(f"/clientes/{c.id}", json={"endereco": "Rua A"}).status_code == 200
    assert client_admin.patch(f"/clientes/{c.id}", json={"endereco": "Rua B"}).status_code == 200
    r = client_admin.get(f"/clientes/{c.id}/historico")
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert len(corpo) >= 2
    assert corpo[0]["id"] > corpo[1]["id"]
    assert corpo[0]["alteracoes"]["endereco"][1] == "Rua B"
    assert corpo[0]["absorvido_de"] is None


def test_get_historico_404(client_admin):
    assert client_admin.get("/clientes/99999/historico").status_code == 404
    assert client_admin.get("/empresas/99999/historico").status_code == 404


def test_get_historico_agente_403(client_agente, db_session):
    c = _cliente(db_session)
    assert client_agente.get(f"/clientes/{c.id}/historico").status_code == 403


def test_get_historico_empresa(client_admin, db_session):
    c = _cliente(db_session)
    emp = Empresa(nome="Filial", cgc=CNPJ_FILIAL, cliente=c.id)
    db_session.add(emp)
    db_session.commit()
    r = client_admin.put(f"/empresas/{emp.id}", json={
        "nome": "Filial Norte", "documento": CNPJ_FILIAL, "matriz": c.id})
    assert r.status_code == 200, r.text
    r = client_admin.get(f"/empresas/{emp.id}/historico")
    assert r.status_code == 200, r.text
    assert r.json() and r.json()[0]["alteracoes"]["nome"] == ["Filial", "Filial Norte"]
