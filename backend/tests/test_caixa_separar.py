"""Separar OS em caixa nova, na mesma fase (caso da caixa 1285, 09/12/2026)."""
from datetime import date

import pytest

from app.core.separar_caixa import FASES_SEPARAVEIS, motivo_recusa
from app.models import Caixa, Cliente, Equipamento, EquipamentoCliente, LogOS, Ordem


def _caixa(db, fase=6):
    """Caixa com 1 OS do cliente A, 2 do cliente B e 1 cancelada do A.
    Devolve (caixa_id, os_a, [os_b1, os_b2], os_cancelada)."""
    eq = Equipamento(descricao="Mercury")
    db.add(eq); db.flush()
    a = Cliente(nome="Agro Paranagua"); b = Cliente(nome="Agro Sao Francisco")
    db.add_all([a, b]); db.flush()
    cx = Caixa(obs="Agro Paranagua", fase=fase, data=date(2026, 11, 19), cliente_principal=a.id)
    db.add(cx); db.flush()

    def os_(cli, serie, fase_os):
        ec = EquipamentoCliente(cliente=cli.id, equipamento=eq.id, serie=serie)
        db.add(ec); db.flush()
        o = Ordem(cliente=cli.id, equipamento_cliente=ec.id, fase=fase_os, situacao="E",
                  caixa=cx.id, desfecho_lab="concluido")
        db.add(o); db.flush()
        return o.id

    fase_os = fase if fase is not None else 9
    oa = os_(a, "A1", fase_os)
    ob = [os_(b, "B1", fase_os), os_(b, "B2", fase_os)]
    oc = os_(a, "A2", 9)
    db.commit()
    return cx.id, oa, ob, oc


@pytest.fixture()
def integracoes(monkeypatch):
    chamadas = {"taskhs": [], "growthhs": []}
    monkeypatch.setattr("app.api.caixas.agendar_espelhamento_caixa",
                        lambda db, bt, cx: chamadas["taskhs"].append(cx.id))
    monkeypatch.setattr("app.api.caixas.agendar_card_caixa",
                        lambda db, bt, cx: chamadas["growthhs"].append(cx.id))
    return chamadas


# --- nucleo puro ---------------------------------------------------------------

def test_fases_separaveis():
    assert FASES_SEPARAVEIS == (4, 5, 6)


@pytest.mark.parametrize("fase", [10, 7, 8, 9, None])
def test_motivo_fase_fora(fase):
    assert motivo_recusa(fase, [1, 2], [1])[0] == 409


def test_motivo_repetidos():
    assert motivo_recusa(6, [1, 2, 3], [2, 2])[0] == 422


def test_motivo_os_fora_da_caixa():
    st, msg = motivo_recusa(6, [1, 2], [3])
    assert st == 409 and "#3" in msg


def test_motivo_todas_as_ativas():
    st, msg = motivo_recusa(6, [1, 2], [2, 1])
    assert st == 409 and "pelo menos uma" in msg


def test_motivo_ok():
    assert motivo_recusa(6, [1, 2, 3], [2, 3]) is None


# --- rota ----------------------------------------------------------------------

def test_separa_varias_os_numa_caixa_nova_mesma_fase(client_exp, db_session, integracoes):
    cx_id, oa, ob, oc = _caixa(db_session)
    r = client_exp.post(f"/caixas/{cx_id}/separar", json={"ordens": ob})
    assert r.status_code == 201, r.text
    nova = r.json()
    assert nova["id"] != cx_id
    assert nova["fase"] == 6
    assert nova["data"] == "2026-11-19"
    assert nova["obs"] == "Agro Sao Francisco"
    assert nova["numero_proposta"] is None
    assert sorted(o["id"] for o in nova["ordens"]) == sorted(ob)

    db_session.expire_all()
    origem = db_session.get(Caixa, cx_id)
    assert sorted(o.id for o in origem.ordens) == sorted([oa, oc])
    assert origem.cliente_principal == db_session.get(Ordem, oa).cliente
    assert db_session.get(Caixa, nova["id"]).cliente_principal == db_session.get(Ordem, ob[0]).cliente
    for oid in ob:
        o = db_session.get(Ordem, oid)
        assert o.fase == 6 and o.desfecho_lab == "concluido"
        textos = [l.texto for l in db_session.query(LogOS).filter(LogOS.os == oid)]
        assert any(f"caixa nova #{nova['id']}" in t for t in textos)
    textos_a = [l.texto for l in db_session.query(LogOS).filter(LogOS.os == oa)]
    assert any("separada" in t for t in textos_a)


@pytest.mark.parametrize("fase", [10, 7, 8, None])
def test_recusa_fase_fora_da_janela(client_exp, db_session, integracoes, fase):
    cx_id, _, ob, _ = _caixa(db_session, fase=fase)
    r = client_exp.post(f"/caixas/{cx_id}/separar", json={"ordens": ob})
    assert r.status_code == 409, r.text


def test_recusa_os_cancelada(client_exp, db_session, integracoes):
    cx_id, _, _, oc = _caixa(db_session)
    r = client_exp.post(f"/caixas/{cx_id}/separar", json={"ordens": [oc]})
    assert r.status_code == 409


def test_recusa_os_de_outra_caixa(client_exp, db_session, integracoes):
    cx1, _, ob, _ = _caixa(db_session)
    cx2, *_ = _caixa(db_session)
    r = client_exp.post(f"/caixas/{cx2}/separar", json={"ordens": ob})
    assert r.status_code == 409


def test_recusa_separar_todas_as_ativas(client_exp, db_session, integracoes):
    cx_id, oa, ob, _ = _caixa(db_session)
    r = client_exp.post(f"/caixas/{cx_id}/separar", json={"ordens": [oa, *ob]})
    assert r.status_code == 409
    assert "pelo menos uma" in r.json()["detail"]


@pytest.mark.parametrize("corpo", [{"ordens": []}, "repetida"])
def test_recusa_lista_vazia_ou_repetida(client_exp, db_session, integracoes, corpo):
    cx_id, _, ob, _ = _caixa(db_session)
    if corpo == "repetida":
        corpo = {"ordens": [ob[0], ob[0]]}
    r = client_exp.post(f"/caixas/{cx_id}/separar", json=corpo)
    assert r.status_code == 422


def test_caixa_inexistente(client_exp, integracoes):
    assert client_exp.post("/caixas/999999/separar", json={"ordens": [1]}).status_code == 404


def test_funcao_sem_permissao(client_lab, db_session, integracoes):
    cx_id, _, ob, _ = _caixa(db_session)
    assert client_lab.post(f"/caixas/{cx_id}/separar", json={"ordens": ob}).status_code == 403


def test_integracoes_no_posvendas(client_exp, db_session, integracoes):
    cx_id, _, ob, _ = _caixa(db_session, fase=6)
    nova = client_exp.post(f"/caixas/{cx_id}/separar", json={"ordens": ob}).json()
    assert sorted(integracoes["taskhs"]) == sorted([cx_id, nova["id"]])
    assert integracoes["growthhs"] == [nova["id"]]


@pytest.mark.parametrize("fase", [4, 5])
def test_antes_do_posvendas_nao_cria_card_no_growthhs(client_exp, db_session, integracoes, fase):
    cx_id, _, ob, _ = _caixa(db_session, fase=fase)
    nova = client_exp.post(f"/caixas/{cx_id}/separar", json={"ordens": ob}).json()
    assert nova["fase"] == fase
    assert sorted(integracoes["taskhs"]) == sorted([cx_id, nova["id"]])
    assert integracoes["growthhs"] == []


# --- correcoes da revisao final ------------------------------------------------

from app.core.config import settings  # noqa: E402
from app.core.separar_caixa import principal_apos  # noqa: E402


def _caixa_com_modulo(db, fase=6):
    """Caixa com 1 Mercury do cliente A e 1 Modulo do cliente B. (cx, os_mercury, os_modulo)"""
    a = Cliente(nome="A"); b = Cliente(nome="B")
    db.add_all([a, b]); db.flush()
    merc = Equipamento(descricao="Mercury"); db.add(merc); db.flush()
    mod = db.get(Equipamento, settings.EQUIPAMENTO_MODULO_ID)
    if mod is None:
        mod = Equipamento(id=settings.EQUIPAMENTO_MODULO_ID, descricao="Modulo")
        db.add(mod); db.flush()
    cx = Caixa(obs="mista", fase=fase, data=date(2026, 11, 19), cliente_principal=a.id)
    db.add(cx); db.flush()
    ids = []
    for cli, eq in ((a, merc), (b, mod)):
        ec = EquipamentoCliente(cliente=cli.id, equipamento=eq.id, serie=f"M{eq.id}-{cx.id}")
        db.add(ec); db.flush()
        o = Ordem(cliente=cli.id, equipamento_cliente=ec.id, fase=fase, situacao="E",
                  caixa=cx.id, desfecho_lab="concluido")
        db.add(o); db.flush(); ids.append(o.id)
    db.commit()
    return cx.id, ids[0], ids[1]


@pytest.mark.parametrize("qual", ["sai_mercury", "sai_modulo"])
def test_posvendas_recusa_deixar_caixa_so_de_modulo(client_exp, db_session, integracoes, qual):
    """Caixa 100% Modulo nao tem saida da fase 6 (PROXIMA_SO_MODULO nao tem a 6)."""
    cx_id, merc, mod = _caixa_com_modulo(db_session, fase=6)
    pedidas = [merc] if qual == "sai_mercury" else [mod]
    r = client_exp.post(f"/caixas/{cx_id}/separar", json={"ordens": pedidas})
    assert r.status_code == 409, r.text
    assert "Módulo" in r.json()["detail"]


def test_laboratorio_permite_separar_o_modulo(client_exp, db_session, integracoes):
    """Na 5 a rota e' recalculada no avanco: a caixa so de Modulo segue para o Financeiro."""
    cx_id, _, mod = _caixa_com_modulo(db_session, fase=5)
    assert client_exp.post(f"/caixas/{cx_id}/separar", json={"ordens": [mod]}).status_code == 201


def test_principal_apos():
    assert principal_apos(7, [7, 8]) == 7          # continua na caixa: mantem
    assert principal_apos(7, [8, 8]) == 8          # saiu, sobrou um cliente: ele
    assert principal_apos(7, [8, 9]) is None       # saiu, sobraram varios: escolha no avanco
    assert principal_apos(None, [8]) == 8


def test_principal_nao_fica_orfao(client_exp, db_session, integracoes):
    """Principal B sai com todas as OS dele; ficam A e C -> original sem principal orfao,
    e a nova herda o B."""
    cx_id, oa, ob, _ = _caixa(db_session, fase=4)
    cx = db_session.get(Caixa, cx_id)
    b_id = db_session.get(Ordem, ob[0]).cliente
    c = Cliente(nome="C"); db_session.add(c); db_session.flush()
    ec = EquipamentoCliente(cliente=c.id, equipamento=db_session.get(Ordem, oa).equipamento_rel.equipamento, serie="C1")
    db_session.add(ec); db_session.flush()
    db_session.add(Ordem(cliente=c.id, equipamento_cliente=ec.id, fase=4, situacao="E", caixa=cx_id))
    cx.cliente_principal = b_id
    db_session.commit()
    nova = client_exp.post(f"/caixas/{cx_id}/separar", json={"ordens": ob}).json()
    db_session.expire_all()
    assert db_session.get(Caixa, cx_id).cliente_principal is None
    assert nova["cliente_principal"] == b_id
