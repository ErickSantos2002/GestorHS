"""Expedicao cancela a CAIXA em qualquer fase ativa, nao so nas fases dela.

As demais funcoes continuam presas a regra da funcao da fase."""


def test_expedicao_cancela_caixa_no_laboratorio(client_exp, caixa_lab_um_pendente):
    r = client_exp.post(f"/caixas/{caixa_lab_um_pendente}/cancelar", json={"motivo": "cliente desistiu"})
    assert r.status_code == 200
    assert r.json()["fase"] is None
    assert all(o["fase"] == 9 for o in r.json()["ordens"])


def test_expedicao_cancela_caixa_no_posvendas(client_exp, caixa_posvendas):
    r = client_exp.post(f"/caixas/{caixa_posvendas}/cancelar", json={"motivo": "x"})
    assert r.status_code == 200


def test_expedicao_cancela_caixa_no_financeiro(client_exp, caixa_financeiro):
    r = client_exp.post(f"/caixas/{caixa_financeiro}/cancelar", json={"motivo": "x"})
    assert r.status_code == 200


def test_expedicao_nao_cancela_caixa_finalizada(client_exp, caixa_preparando, db_session):
    from app.models import Caixa
    cx = db_session.get(Caixa, caixa_preparando)
    cx.fase = 8
    db_session.commit()
    r = client_exp.post(f"/caixas/{caixa_preparando}/cancelar", json={"motivo": "x"})
    assert r.status_code == 403


def test_laboratorio_segue_sem_cancelar_caixa_fora_da_fase_dele(client_lab, caixa_recebido):
    r = client_lab.post(f"/caixas/{caixa_recebido}/cancelar", json={"motivo": "x"})
    assert r.status_code == 403


def test_expedicao_segue_sem_avancar_caixa_fora_da_fase_dela(client_exp, caixa_lab_todos_terminais):
    """A excecao e' so para cancelar: avancar continua preso a funcao da fase."""
    r = client_exp.post(f"/caixas/{caixa_lab_todos_terminais}/avancar", json={})
    assert r.status_code == 403
