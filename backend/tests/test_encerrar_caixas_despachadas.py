"""Encerramento das caixas ja despachadas (card do TaskHS em Despachado) que ficaram
abertas no GestorHS. Finaliza tudo, inclusive OS sem laboratorio, com o marcador do TI
no lugar do rastreio."""
import pytest

from app.models import Caixa, Cliente, Equipamento, EquipamentoCliente, LogOS, Ordem
from app.models.ordem import Ordem as OrdemModel
from app.scripts.encerrar_caixas_despachadas import DESPACHADAS, MARCADOR, processar


@pytest.fixture(autouse=True)
def _fases(fases_seed):
    """`caixas.fase` e `ordens.fase` sao FK para `fases`."""


def _caixa(db, *, fase=6, desfechos=("concluido",), canceladas=0):
    cli = Cliente(nome="Cliente X")
    eq = db.query(Equipamento).filter(Equipamento.id == 1).one_or_none()
    if eq is None:
        eq = Equipamento(id=1, descricao="Equipamento 1")
        db.add(eq)
    db.add(cli); db.flush()
    cx = Caixa(obs="Caixa", fase=fase)
    db.add(cx); db.flush()
    ids = []
    for i, desf in enumerate(desfechos):
        ec = EquipamentoCliente(cliente=cli.id, equipamento=eq.id, serie=f"S-{cx.id}-{i}")
        db.add(ec); db.flush()
        o = Ordem(cliente=cli.id, equipamento_cliente=ec.id, fase=fase, situacao="E",
                  caixa=cx.id, desfecho_lab=desf)
        db.add(o); db.flush(); ids.append(o.id)
    for i in range(canceladas):
        ec = EquipamentoCliente(cliente=cli.id, equipamento=eq.id, serie=f"C-{cx.id}-{i}")
        db.add(ec); db.flush()
        o = Ordem(cliente=cli.id, equipamento_cliente=ec.id, fase=9, situacao="C",
                  caixa=cx.id, desfecho_lab="pendente")
        db.add(o); db.flush(); ids.append(o.id)
    db.commit()
    return cx.id, ids


def test_marcador_cabe_na_coluna():
    assert len(MARCADOR) <= OrdemModel.__table__.c.cod_retorno.type.length


def test_lista_tem_as_145_caixas():
    assert len(DESPACHADAS) == 145
    assert all(card and dia for card, dia, _ in DESPACHADAS.values())


def test_simula_por_padrao_sem_gravar(db_session):
    cx_id, (os_id,) = _caixa(db_session)
    r = processar(db_session, despachadas={cx_id: (1, "2026-08-10", "AD1BR")}, aplicar=False)

    assert r["caixas"] == 1 and r["ordens"] == 1
    assert db_session.get(Caixa, cx_id).fase == 6
    assert db_session.get(Ordem, os_id).fase == 6
    assert db_session.query(LogOS).count() == 0


def test_aplicar_finaliza_com_marcador_e_data_do_despacho(db_session):
    cx_id, (os_id,) = _caixa(db_session)
    processar(db_session, despachadas={cx_id: (669, "2026-08-10", "AD770191297BR")}, aplicar=True)

    assert db_session.get(Caixa, cx_id).fase == 8
    o = db_session.get(Ordem, os_id)
    assert (o.fase, o.situacao, o.cod_retorno) == (8, "F", MARCADOR)
    assert o.data_retorno.date().isoformat() == "2026-08-10"
    log = db_session.query(LogOS).filter(LogOS.os == os_id).one()
    assert "card 669" in log.texto and "AD770191297BR" in log.texto


def test_os_sem_laboratorio_tambem_finaliza_sem_tocar_desfecho(db_session):
    """Decisao do Erick: finalizar tudo. Mas nao inventa desfecho de laboratorio."""
    cx_id, (a, b) = _caixa(db_session, fase=4, desfechos=("pendente", "concluido"))
    r = processar(db_session, despachadas={cx_id: (1, "2026-08-03", "")}, aplicar=True)

    assert r["detalhes"][0]["sem_lab"] == 1
    oa = db_session.get(Ordem, a)
    assert oa.fase == 8 and oa.desfecho_lab == "pendente"
    assert db_session.get(Ordem, b).fase == 8


def test_nao_marca_pago_nem_aceite(db_session):
    cx_id, (os_id,) = _caixa(db_session, fase=7)
    processar(db_session, despachadas={cx_id: (1, "2026-11-19", "")}, aplicar=True)
    o = db_session.get(Ordem, os_id)
    assert not o.pago and not o.aceite


def test_os_cancelada_nao_e_tocada(db_session):
    cx_id, (ativa, cancelada) = _caixa(db_session, canceladas=1)
    r = processar(db_session, despachadas={cx_id: (1, "2026-11-23", "")}, aplicar=True)

    assert r["ordens"] == 1
    c = db_session.get(Ordem, cancelada)
    assert c.fase == 9 and c.cod_retorno is None


def test_rodar_de_novo_nao_faz_nada(db_session):
    cx_id, _ = _caixa(db_session)
    lote = {cx_id: (1, "2026-08-10", "")}
    processar(db_session, despachadas=lote, aplicar=True)
    r = processar(db_session, despachadas=lote, aplicar=True)

    assert r["caixas"] == 0 and r["puladas"] == [(cx_id, 8)]
    assert db_session.query(LogOS).count() == 1


def test_caixa_inexistente_e_reportada(db_session):
    r = processar(db_session, despachadas={999999: (1, "2026-08-10", "")}, aplicar=False)
    assert r["ausentes"] == [999999] and r["caixas"] == 0
