"""Proposta faturada em outro CNPJ: o faturamento so VINCULA a um cadastro
(Cliente ou Empresa) e congela uma copia dele, com a inscricao estadual."""
import pytest

from app.core import proposta_servico as ps
from app.models import Cliente, Empresa, Proposta, PropostaVersao
from app.schemas.proposta import FaturamentoVinculoIn, PropostaCreate, PropostaUpdate

CNPJ_A = "08857492000148"
CNPJ_B = "11222333000181"
CNPJ_E = "36312056000552"

NOVAS_CHAVES_SNAPSHOT = ("faturamento_nome", "faturamento_documento")


def _add(db, obj):
    db.add(obj); db.commit(); db.refresh(obj)
    return obj


@pytest.fixture()
def a(db_session):
    return _add(db_session, Cliente(nome="ACME", cgc=CNPJ_A))


@pytest.fixture()
def b(db_session):
    return _add(db_session, Cliente(nome="BETA LTDA", cgc=CNPJ_B, insc_est="123"))


@pytest.fixture()
def e(db_session, a):
    return _add(db_session, Empresa(nome="ACME FILIAL", cgc=CNPJ_E, cliente=a.id, insc_est=" 456 "))


def _dest(cliente):
    return {"tipo": "cliente", "id": cliente.id, "nome": cliente.nome}


def _criar(client, cliente, fat=None):
    corpo = {"destinatario": _dest(cliente)}
    if fat is not None:
        corpo["faturamento"] = fat
    r = client.post("/propostas", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


def test_criar_com_faturamento_congela_copia(client_comercial, a, b):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    assert p["faturamento"]["documento"] == CNPJ_B
    assert p["faturamento"]["inscricao_estadual"] == "123"
    assert p["faturamento"]["nome"] == "BETA LTDA"
    assert p["faturar_cliente"] == b.id and p["faturar_empresa"] is None
    # o destinatario nao ganha a chave nova
    assert "inscricao_estadual" not in p["destinatario"]


def test_criar_com_faturamento_empresa(client_comercial, b, e):
    p = _criar(client_comercial, b, {"tipo": "empresa", "id": e.id})
    assert p["faturar_empresa"] == e.id
    assert p["faturar_cliente"] is None
    assert p["faturamento"]["documento"] == CNPJ_E
    assert p["faturamento"]["inscricao_estadual"] == "456"


def test_put_sem_campo_nao_mexe(client_comercial, a, b):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    r = client_comercial.put(f"/propostas/{p['id']}", json={"desconto": 10})
    assert r.status_code == 200, r.text
    assert r.json()["faturar_cliente"] == b.id
    assert r.json()["faturamento"] == p["faturamento"]


def test_put_null_remove(client_comercial, db_session, a, b):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": None})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["faturamento"] is None and j["faturar_cliente"] is None and j["faturar_empresa"] is None
    db_session.expire_all()
    prop = db_session.get(Proposta, p["id"])
    assert (prop.faturamento, prop.faturar_cliente, prop.faturar_empresa) == (None, None, None)


def test_put_troca_recongela(client_comercial, db_session, a, b, e):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    b.nome = "BETA RENOMEADA"; db_session.commit()
    # mesmo vinculo, cadastro ativo: recongela
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 200, r.text
    assert r.json()["faturamento"]["nome"] == "BETA RENOMEADA"
    # troca para empresa: zera a FK do cliente
    e.nome = "FILIAL EDITADA"; db_session.commit()
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": {"tipo": "empresa", "id": e.id}})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["faturar_empresa"] == e.id and j["faturar_cliente"] is None
    assert j["faturamento"]["nome"] == "FILIAL EDITADA"


def test_faturamento_igual_ao_destinatario_422(client_comercial, a, e):
    r = client_comercial.post("/propostas", json={"destinatario": _dest(a),
                                                  "faturamento": {"tipo": "cliente", "id": a.id}})
    assert r.status_code == 422
    assert r.json()["detail"] == "faturamento igual ao destinatário"
    # destinatario empresa: faturar na mesma empresa recusa; na matriz, aceita
    corpo = {"destinatario": {"tipo": "empresa", "id": e.id, "nome": e.nome, "matriz": a.id}}
    r = client_comercial.post("/propostas", json={**corpo, "faturamento": {"tipo": "empresa", "id": e.id}})
    assert r.status_code == 422
    r = client_comercial.post("/propostas", json={**corpo, "faturamento": {"tipo": "cliente", "id": a.id}})
    assert r.status_code == 201, r.text


def test_faturamento_igual_ao_destinatario_final_no_put(client_comercial, a, b):
    """A comparacao vale contra o destinatario DEPOIS de aplicado o bloco."""
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    r = client_comercial.put(f"/propostas/{p['id']}", json={
        "destinatario": _dest(b), "faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 422
    r = client_comercial.put(f"/propostas/{p['id']}", json={
        "destinatario": _dest(b), "faturamento": {"tipo": "cliente", "id": a.id}})
    assert r.status_code == 200, r.text
    assert r.json()["faturar_cliente"] == a.id


def test_faturamento_inexistente_422(client_comercial, a):
    r = client_comercial.post("/propostas", json={"destinatario": _dest(a),
                                                  "faturamento": {"tipo": "cliente", "id": 9999}})
    assert r.status_code == 422
    r = client_comercial.post("/propostas", json={"destinatario": _dest(a),
                                                  "faturamento": {"tipo": "empresa", "id": 9999}})
    assert r.status_code == 422


def test_faturamento_inativo_409(client_comercial, db_session, a, b):
    b.ativo = False; db_session.commit()
    r = client_comercial.post("/propostas", json={"destinatario": _dest(a),
                                                  "faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 409


def test_put_mesmo_vinculo_com_cadastro_desativado_mantem_copia(client_comercial, db_session, a, b):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    b.nome = "NAO DEVE APARECER"; b.ativo = False; db_session.commit()
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 200, r.text
    assert r.json()["faturamento"] == p["faturamento"]
    assert r.json()["faturar_cliente"] == b.id


def test_duplicar_leva_faturamento_sem_recongelar(client_comercial, db_session, a, b):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    b.nome = "BETA MUDOU"; db_session.commit()
    r = client_comercial.post(f"/propostas/{p['id']}/duplicar")
    assert r.status_code == 201, r.text
    nova = r.json()
    assert nova["faturamento"] == p["faturamento"]
    assert nova["faturar_cliente"] == b.id and nova["faturar_empresa"] is None


@pytest.fixture()
def como(client, fases_seed, agente):
    def _como(email):
        client.headers["Authorization"] = f"Bearer {agente(email)}"
        return client
    return _como


def test_agente_pode_vincular_faturamento(como, usuario_comercial, a, b, e):
    c = como("comercial@hs.com")
    r = c.post("/propostas", json={"destinatario": {"tipo": "cliente", "id": a.id},
                                   "faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 201, r.text
    assert r.json()["faturar_cliente"] == b.id
    assert r.json()["faturamento"]["documento"] == CNPJ_B
    r = c.put(f"/propostas/{r.json()['id']}", json={"faturamento": {"tipo": "empresa", "id": e.id}})
    assert r.status_code == 200, r.text
    assert r.json()["faturar_empresa"] == e.id and r.json()["faturar_cliente"] is None
    # bloco com dados continua proibido no faturamento (extra="forbid")
    r = c.put(f"/propostas/{r.json()['id']}", json={"faturamento": {"tipo": "cliente", "id": b.id, "nome": "X"}})
    assert r.status_code == 422


def test_versao_guarda_faturamento(client_comercial, db_session, a, b):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": None})
    assert r.status_code == 200, r.text
    versoes = db_session.query(PropostaVersao).filter(PropostaVersao.proposta == p["id"]).all()
    assert versoes[0].snapshot["faturamento_documento"] == CNPJ_B
    assert versoes[0].snapshot["faturamento_nome"] == "BETA LTDA"


def test_proposta_sem_faturamento_saida_inalterada(client_comercial, db_session, a):
    p = _criar(client_comercial, a)
    assert p["faturamento"] is None
    assert p["faturar_cliente"] is None and p["faturar_empresa"] is None
    r = client_comercial.put(f"/propostas/{p['id']}", json={"desconto": 5})
    assert r.status_code == 200
    [v] = db_session.query(PropostaVersao).filter(PropostaVersao.proposta == p["id"]).all()
    for chave in NOVAS_CHAVES_SNAPSHOT:
        assert v.snapshot.get(chave) is None


# --- faturamento_mudou (atributo transitorio lido pelo reespelhamento) -------

def test_faturamento_mudou_em_cada_caminho(db_session, a, b):
    fat_b = FaturamentoVinculoIn(tipo="cliente", id=b.id)
    vinc = dict(vinculo=(a.id, None), copia={"nome": "ACME"})

    sem = ps.criar_proposta(db_session, PropostaCreate(), vendedor="x", **vinc)
    assert sem.faturamento_mudou is False

    p = ps.criar_proposta(db_session, PropostaCreate(faturamento=fat_b), vendedor="x", **vinc)
    assert p.faturamento_mudou is True

    p = ps.atualizar_proposta(db_session, p, PropostaUpdate(desconto=1), alterado_por="x")
    assert p.faturamento_mudou is False           # campo ausente

    p = ps.atualizar_proposta(db_session, p, PropostaUpdate(faturamento=fat_b), alterado_por="x")
    assert p.faturamento_mudou is False           # mesmo vinculo, mesma copia

    b.nome = "BETA NOVA"; db_session.commit()
    p = ps.atualizar_proposta(db_session, p, PropostaUpdate(faturamento=fat_b), alterado_por="x")
    assert p.faturamento_mudou is True            # recongelou com outro nome

    p = ps.atualizar_proposta(db_session, p, PropostaUpdate(faturamento=None), alterado_por="x")
    assert p.faturamento_mudou is True            # removeu

    p = ps.atualizar_proposta(db_session, p, PropostaUpdate(faturamento=None), alterado_por="x")
    assert p.faturamento_mudou is False           # nada a remover


def test_aplicar_faturamento_mantem_uma_fk_so(db_session, a, b, e):
    p = Proposta(numero=1, cliente=a.id, faturar_cliente=b.id)
    db_session.add(p); db_session.flush()
    assert ps.aplicar_faturamento(db_session, p, FaturamentoVinculoIn(tipo="empresa", id=e.id)) is True
    assert (p.faturar_cliente, p.faturar_empresa) == (None, e.id)


# --- reespelhamento do card do TaskHS ---------------------------------------

@pytest.fixture()
def taskhs_captura(monkeypatch, fases_seed):
    from app.core.config import settings
    from app.integrations import taskhs_client
    monkeypatch.setattr(settings, "TASKHS_BASE_URL", "http://taskhs.test/api")
    monkeypatch.setattr(settings, "TASKHS_API_KEY", "k-123")
    chamadas = []
    monkeypatch.setattr(taskhs_client, "enviar_card", lambda payload: chamadas.append(payload))
    return chamadas


def _caixa_da_proposta(db, os_base, numero, fase):
    from app.models import Caixa, Ordem
    cx = Caixa(cliente_principal=os_base["cliente"], fase=fase, numero_proposta=numero)
    db.add(cx); db.commit(); db.refresh(cx)
    o = Ordem(cliente=os_base["cliente"], equipamento_cliente=os_base["equipamento_cliente"],
              fase=fase, tipo_servico="C", situacao="E", caixa=cx.id)
    db.add(o); db.commit()
    return cx


def test_mudar_faturamento_reespelha_caixa_na_fase_10(client_comercial, db_session, a, b, os_base,
                                                      taskhs_captura):
    p = _criar(client_comercial, a)
    cx = _caixa_da_proposta(db_session, os_base, p["numero"], 10)
    taskhs_captura.clear()
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 200, r.text
    assert len(taskhs_captura) == 1
    assert taskhs_captura[0]["external_id"] == str(cx.id)
    assert taskhs_captura[0]["obs4"].startswith("- FATURAR EM: BETA LTDA")


def test_mudar_faturamento_nao_reespelha_caixa_na_fase_6(client_comercial, db_session, a, b, os_base,
                                                         taskhs_captura):
    """Na fase 6 a obs4 ainda nao aparece e o sync arrastaria cards movidos a mao."""
    p = _criar(client_comercial, a)
    _caixa_da_proposta(db_session, os_base, p["numero"], 6)
    taskhs_captura.clear()
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 200, r.text
    assert taskhs_captura == []


def test_mudar_faturamento_nao_reespelha_caixa_na_fase_7(client_comercial, db_session, a, b, os_base,
                                                         taskhs_captura):
    p = _criar(client_comercial, a)
    _caixa_da_proposta(db_session, os_base, p["numero"], 7)
    taskhs_captura.clear()
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 200, r.text
    assert taskhs_captura == []


def test_put_sem_mudar_faturamento_nao_reespelha(client_comercial, db_session, a, b, os_base,
                                                 taskhs_captura):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    _caixa_da_proposta(db_session, os_base, p["numero"], 10)
    taskhs_captura.clear()
    r = client_comercial.put(f"/propostas/{p['id']}", json={"observacao": "x"})
    assert r.status_code == 200, r.text
    assert taskhs_captura == []


def test_agente_mudar_faturamento_reespelha(como, usuario_comercial, db_session, a, b, os_base,
                                            taskhs_captura):
    c = como("comercial@hs.com")
    r = c.post("/propostas", json={"destinatario": {"tipo": "cliente", "id": a.id}})
    assert r.status_code == 201, r.text
    _caixa_da_proposta(db_session, os_base, r.json()["numero"], 10)
    taskhs_captura.clear()
    r = c.put(f"/propostas/{r.json()['id']}", json={"faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 200, r.text
    assert len(taskhs_captura) == 1


# --- onda final: proposta faturada, mensagens ------------------------------

def _faturar(db, proposta_id):
    p = db.get(Proposta, proposta_id)
    p.faturada = True
    db.commit()


def test_faturada_recusa_trocar_faturamento(client_comercial, db_session, a, b, e):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    _faturar(db_session, p["id"])
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": {"tipo": "empresa", "id": e.id}})
    assert r.status_code == 409
    assert r.json()["detail"] == "proposta já faturada: desfaça o faturamento para trocar o CNPJ"


def test_faturada_recusa_remover_faturamento(client_comercial, db_session, a, b):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    _faturar(db_session, p["id"])
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": None})
    assert r.status_code == 409
    db_session.expire_all()
    assert db_session.get(Proposta, p["id"]).faturar_cliente == b.id


def test_faturada_aceita_reenviar_o_mesmo_vinculo(client_comercial, db_session, a, b):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    _faturar(db_session, p["id"])
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 200, r.text


def test_faturada_sem_faturamento_gravado_aceita_null(client_comercial, db_session, a):
    p = _criar(client_comercial, a)
    _faturar(db_session, p["id"])
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": None})
    assert r.status_code == 200, r.text


def test_nao_faturada_troca_normalmente(client_comercial, a, b, e):
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    r = client_comercial.put(f"/propostas/{p['id']}", json={"faturamento": {"tipo": "empresa", "id": e.id}})
    assert r.status_code == 200, r.text


def test_destinatario_novo_igual_ao_faturamento_gravado_422(client_comercial, a, b):
    """PUT com destinatario = faturamento gravado e sem o campo `faturamento`."""
    p = _criar(client_comercial, a, {"tipo": "cliente", "id": b.id})
    r = client_comercial.put(f"/propostas/{p['id']}", json={"destinatario": _dest(b)})
    assert r.status_code == 422
    assert r.json()["detail"] == "faturamento igual ao destinatário"


def test_faturamento_inativo_mensagem_nomeia_o_cadastro_de_faturamento(client_comercial, db_session, a, b):
    b.ativo = False; db_session.commit()
    r = client_comercial.post("/propostas", json={"destinatario": _dest(a),
                                                  "faturamento": {"tipo": "cliente", "id": b.id}})
    assert r.status_code == 409
    assert r.json()["detail"] == "cadastro de faturamento: cliente desativado"


def test_faturamento_inexistente_mensagem_nomeia_o_cadastro_de_faturamento(client_comercial, a):
    r = client_comercial.post("/propostas", json={"destinatario": _dest(a),
                                                  "faturamento": {"tipo": "empresa", "id": 9999}})
    assert r.status_code == 422
    assert r.json()["detail"] == "cadastro de faturamento: empresa nao encontrada"
