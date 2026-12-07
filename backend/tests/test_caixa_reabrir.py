"""Reabrir caixa encerrada: caixa NOVA, mesmos aparelhos, do Recebido."""
import pytest

from app.models import Caixa, Cliente, Equipamento, EquipamentoCliente, LogOS, Ordem


def _aparelho(db, cli_id, serie):
    eq = Equipamento(descricao=f"Eq {serie}")
    db.add(eq)
    db.flush()
    ec = EquipamentoCliente(cliente=cli_id, equipamento=eq.id, serie=serie)
    db.add(ec)
    db.flush()
    return ec


def _caixa_com_os(db, fase_caixa, fase_os, n=2):
    cli = Cliente(nome="INPASA")
    db.add(cli)
    db.flush()
    cx = Caixa(obs="INPASA SINOP", fase=fase_caixa, cliente_principal=cli.id, numero_proposta=77)
    db.add(cx)
    db.flush()
    for i in range(n):
        ec = _aparelho(db, cli.id, f"S{i}")
        db.add(Ordem(
            cliente=cli.id, equipamento_cliente=ec.id, fase=fase_os, situacao="C",
            caixa=cx.id, tipo_servico="A", condicao_chegada=None, checklist="1,2",
            pilhas=2, sopradores=3, obs=f"obs {i}", desfecho_lab="concluido",
            calib_cert="CERT-1", cod_retorno="BR123", aceite=True, pago=True,
        ))
    db.commit()
    return cx.id


@pytest.fixture()
def caixa_cancelada(db_session, fases_seed):
    return _caixa_com_os(db_session, None, 9)


@pytest.fixture()
def caixa_finalizada(db_session, fases_seed):
    return _caixa_com_os(db_session, 8, 8)


def test_reabrir_caixa_cancelada_cria_caixa_nova_no_recebido(client_exp, caixa_cancelada, db_session):
    r = client_exp.post(f"/caixas/{caixa_cancelada}/reabrir")
    assert r.status_code == 201, r.text
    nova = r.json()
    assert nova["id"] != caixa_cancelada
    assert nova["fase"] == 4
    assert nova["obs"] == "INPASA SINOP"
    assert nova["numero_proposta"] is None
    assert len(nova["ordens"]) == 2
    antigas = db_session.query(Ordem).filter(Ordem.caixa == caixa_cancelada).all()
    assert {o["equipamento_serie"] for o in nova["ordens"]} == {"S0", "S1"}


def test_os_nova_herda_cadastro_e_zera_o_processo(client_exp, caixa_cancelada, db_session):
    nova = client_exp.post(f"/caixas/{caixa_cancelada}/reabrir").json()
    o = db_session.get(Ordem, nova["ordens"][0]["id"])
    assert (o.fase, o.situacao, o.recebido) == (4, "E", True)
    assert (o.tipo_servico, o.checklist, o.pilhas, o.sopradores) == ("A", "1,2", 2, 3)
    assert o.obs.startswith("obs ")
    assert o.desfecho_lab == "pendente"
    assert o.calib_cert is None and o.cod_retorno is None
    assert o.aceite is False and o.pago is False
    assert o.data_chegada is not None
    ec = db_session.get(EquipamentoCliente, o.equipamento_cliente)
    assert ec.os_atual == o.id


def test_reabrir_deixa_rastro_nos_logs_das_duas_caixas(client_exp, caixa_cancelada, db_session):
    nova = client_exp.post(f"/caixas/{caixa_cancelada}/reabrir").json()
    nova_os = nova["ordens"][0]["id"]
    textos_nova = [l.texto for l in db_session.query(LogOS).filter(LogOS.os == nova_os)]
    assert any(f"caixa #{caixa_cancelada}" in t for t in textos_nova)
    antiga = db_session.query(Ordem).filter(Ordem.caixa == caixa_cancelada).first()
    textos_antiga = [l.texto for l in db_session.query(LogOS).filter(LogOS.os == antiga.id)]
    assert any(f"#{nova['id']}" in t for t in textos_antiga)


def test_caixa_antiga_fica_intacta(client_exp, caixa_cancelada, db_session):
    client_exp.post(f"/caixas/{caixa_cancelada}/reabrir")
    db_session.expire_all()
    cx = db_session.get(Caixa, caixa_cancelada)
    assert cx.fase is None
    assert all(o.fase == 9 for o in cx.ordens)


def test_reabrir_caixa_finalizada(client_exp, caixa_finalizada):
    r = client_exp.post(f"/caixas/{caixa_finalizada}/reabrir")
    assert r.status_code == 201
    assert len(r.json()["ordens"]) == 2


def test_caixa_em_andamento_recusa(client_exp, caixa_recebido):
    r = client_exp.post(f"/caixas/{caixa_recebido}/reabrir")
    assert r.status_code == 409


def test_os_cancelada_avulsa_nao_volta(client_exp, db_session, fases_seed):
    """Na caixa finalizada, a OS cancelada sozinha (aberta por engano) fica de fora."""
    cx_id = _caixa_com_os(db_session, 8, 8, n=1)
    cx = db_session.get(Caixa, cx_id)
    ec = _aparelho(db_session, cx.cliente_principal, "ENGANO")
    db_session.add(Ordem(cliente=cx.cliente_principal, equipamento_cliente=ec.id,
                         fase=9, situacao="C", caixa=cx_id))
    db_session.commit()
    r = client_exp.post(f"/caixas/{cx_id}/reabrir")
    assert r.status_code == 201
    assert [o["equipamento_serie"] for o in r.json()["ordens"]] == ["S0"]
    assert len(r.json()["ordens"]) == 1


def test_os_cancelada_avulsa_antes_de_cancelar_a_caixa_nao_volta(client_exp, db_session, fases_seed):
    """Caixa cancelada: as OS estao todas na 9, entao quem distingue e' o log
    da OS cancelada sozinha ('OS cancelada: ...')."""
    cx_id = _caixa_com_os(db_session, None, 9, n=2)
    avulsa = db_session.query(Ordem).filter(Ordem.caixa == cx_id).order_by(Ordem.id).first()
    db_session.add(LogOS(os=avulsa.id, texto="OS cancelada: aberta por engano"))
    db_session.commit()
    r = client_exp.post(f"/caixas/{cx_id}/reabrir")
    assert r.status_code == 201
    eqs = [o["equipamento_serie"] for o in r.json()["ordens"]]
    assert eqs == ["S1"]
    assert len(eqs) == 1


def test_aparelho_com_os_ativa_recusa(client_exp, caixa_cancelada, db_session):
    antiga = db_session.query(Ordem).filter(Ordem.caixa == caixa_cancelada).first()
    outra = Caixa(fase=4)
    db_session.add(outra)
    db_session.flush()
    db_session.add(Ordem(cliente=antiga.cliente, equipamento_cliente=antiga.equipamento_cliente,
                         fase=4, situacao="E", caixa=outra.id))
    db_session.commit()
    total = db_session.query(Caixa).count()
    r = client_exp.post(f"/caixas/{caixa_cancelada}/reabrir")
    assert r.status_code == 409
    assert "OS ativa" in r.json()["detail"]
    assert db_session.query(Caixa).count() == total


def test_caixa_sem_os_para_reabrir_recusa(client_exp, db_session, fases_seed):
    cx = Caixa(fase=None)
    db_session.add(cx)
    db_session.commit()
    assert client_exp.post(f"/caixas/{cx.id}/reabrir").status_code == 409


def test_funcao_sem_permissao_recusa(client_lab, caixa_cancelada):
    assert client_lab.post(f"/caixas/{caixa_cancelada}/reabrir").status_code == 403


def test_caixa_inexistente_404(client_exp):
    assert client_exp.post("/caixas/999999/reabrir").status_code == 404


# --- fotos: o aparelho e' o mesmo, entao as fotos da chegada voltam junto ---

def _foto(db, upload_dir, ordem, nome, conteudo=b"jpg", legenda=None, gravar=True):
    from app.models import Foto
    if gravar:
        pasta = upload_dir / "os" / str(ordem.id)
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / nome).write_bytes(conteudo)
    f = Foto(os=ordem.id, cliente=ordem.cliente, arquivo=nome, legenda=legenda, tipo="I")
    db.add(f)
    db.commit()
    return f


def test_reabrir_copia_as_fotos_para_a_os_nova(client_exp, caixa_cancelada, db_session, upload_tmp):
    from app.models import Foto
    velha = db_session.query(Ordem).filter(Ordem.caixa == caixa_cancelada).order_by(Ordem.id).first()
    _foto(db_session, upload_tmp, velha, "aaaa.jpg", b"frente", legenda="frente")
    nova = client_exp.post(f"/caixas/{caixa_cancelada}/reabrir").json()
    nova_os = next(o["id"] for o in nova["ordens"] if o["equipamento_serie"] == "S0")
    fotos = db_session.query(Foto).filter(Foto.os == nova_os).all()
    assert len(fotos) == 1
    assert fotos[0].legenda == "frente"
    assert (upload_tmp / "os" / str(nova_os) / fotos[0].arquivo).read_bytes() == b"frente"
    r = client_exp.get(f"/ordens/{nova_os}/fotos/{fotos[0].id}/arquivo")
    assert r.status_code == 200


def test_foto_copiada_e_independente_da_original(client_exp, caixa_cancelada, db_session, upload_tmp):
    """Copia, nao compartilha: excluir a foto da OS nova nao some com a da antiga."""
    from app.models import Foto
    velha = db_session.query(Ordem).filter(Ordem.caixa == caixa_cancelada).order_by(Ordem.id).first()
    _foto(db_session, upload_tmp, velha, "bbbb.jpg")
    nova = client_exp.post(f"/caixas/{caixa_cancelada}/reabrir").json()
    nova_os = next(o["id"] for o in nova["ordens"] if o["equipamento_serie"] == "S0")
    copia = db_session.query(Foto).filter(Foto.os == nova_os).one()
    assert client_exp.delete(f"/fotos/{copia.id}").status_code == 204
    assert (upload_tmp / "os" / str(velha.id) / "bbbb.jpg").exists()


def test_foto_sem_arquivo_em_disco_fica_de_fora(client_exp, caixa_cancelada, db_session, upload_tmp):
    from app.models import Foto
    velha = db_session.query(Ordem).filter(Ordem.caixa == caixa_cancelada).order_by(Ordem.id).first()
    _foto(db_session, upload_tmp, velha, "sumiu.jpg", gravar=False)
    r = client_exp.post(f"/caixas/{caixa_cancelada}/reabrir")
    assert r.status_code == 201
    nova_os = next(o["id"] for o in r.json()["ordens"] if o["equipamento_serie"] == "S0")
    assert db_session.query(Foto).filter(Foto.os == nova_os).count() == 0
