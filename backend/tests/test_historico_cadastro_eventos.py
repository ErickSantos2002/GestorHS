"""Gancho de sessao do historico de cadastro: acumula por flush, grava por transacao."""
from app.models.cadastro_historico import CadastroHistorico
from app.models.cliente import Cliente
from app.models.empresa import Empresa
from app.models.historico_eventos import definir_contexto


def _linhas(db, tipo="cliente"):
    return (db.query(CadastroHistorico).filter(CadastroHistorico.tipo == tipo)
            .order_by(CadastroHistorico.id).all())


def _cliente(db, **kw):
    c = Cliente(nome=kw.pop("nome", "Cliente H"), **kw)
    db.add(c)
    db.commit()
    return c


def _alterados(db, tipo="cliente"):
    return [h for h in _linhas(db, tipo) if h.acao == "alterado"]


def test_criacao_gera_criado(db_session):
    c = _cliente(db_session, endereco="Rua A")
    linhas = _linhas(db_session)
    assert len(linhas) == 1
    h = linhas[0]
    assert h.acao == "criado"
    assert h.cadastro_id == c.id
    assert h.alteracoes["endereco"] == [None, "Rua A"]


def test_alteracao_gera_diff(db_session):
    c = _cliente(db_session, municipio="Vitoria", cep="29000000")
    c.municipio = "Serra"
    c.cep = "29168000"
    db_session.commit()
    alt = _alterados(db_session)
    assert len(alt) == 1
    assert set(alt[0].alteracoes) == {"municipio", "cep"}
    assert alt[0].alteracoes["cep"] == ["29000000", "29168000"]


def test_vazio_igual_nulo_nao_gera(db_session):
    c = _cliente(db_session, bairro=None)
    c.bairro = ""
    db_session.commit()
    assert _alterados(db_session) == []


def test_so_tiny_nao_gera(db_session):
    c = _cliente(db_session)
    c.tiny_status = "pendente"
    db_session.commit()
    assert _alterados(db_session) == []


def test_varios_flushes_uma_linha(db_session):
    c = _cliente(db_session)
    c.endereco = "Rua B"
    db_session.flush()
    c.bairro = "Centro"
    db_session.commit()
    alt = _alterados(db_session)
    assert len(alt) == 1
    assert set(alt[0].alteracoes) == {"endereco", "bairro"}


def test_volta_ao_original_nao_gera(db_session):
    c = _cliente(db_session, cep="11111111")
    c.cep = "22222222"
    db_session.flush()
    c.cep = "11111111"
    db_session.commit()
    assert _alterados(db_session) == []


def test_antes_de_atributo_expirado(db_session):
    c = _cliente(db_session, endereco="Antiga")
    db_session.expire(c)
    c.endereco = "Nova"
    db_session.commit()
    alt = _alterados(db_session)
    assert len(alt) == 1
    assert alt[0].alteracoes["endereco"] == ["Antiga", "Nova"]


def test_rollback_descarta_pendente(db_session):
    c = _cliente(db_session)
    c.endereco = "Rua Rollback"
    db_session.flush()
    db_session.rollback()
    c.obs = "anotado"
    db_session.commit()
    alt = _alterados(db_session)
    assert len(alt) == 1
    assert set(alt[0].alteracoes) == {"obs"}


def test_exclusao_gera_excluido(db_session):
    c = _cliente(db_session, endereco="Rua Velha")
    c.endereco = "Rua Final"
    db_session.commit()
    cid = c.id
    db_session.delete(c)
    db_session.commit()
    exc = [h for h in _linhas(db_session) if h.acao == "excluido"]
    assert len(exc) == 1
    assert exc[0].cadastro_id == cid
    assert exc[0].alteracoes["endereco"] == ["Rua Final", None]


def test_sem_contexto_desconhecida(db_session):
    _cliente(db_session)
    h = _linhas(db_session)[0]
    assert h.origem == "desconhecida"
    assert h.usuario is None
    assert h.usuario_nome is None


def test_contexto_e_origem_callable(db_session, usuario_admin):
    definir_contexto(db_session, usuario_admin, lambda: "Proposta 7")
    _cliente(db_session)
    h = _linhas(db_session)[0]
    assert h.origem == "Proposta 7"
    assert h.usuario == usuario_admin.id
    assert h.usuario_nome == usuario_admin.nome


def test_contexto_agente(db_session, usuario_admin):
    usuario_admin.via_agente = "guardi"
    definir_contexto(db_session, usuario_admin, "Tela de Clientes")
    _cliente(db_session)
    h = _linhas(db_session)[0]
    assert h.usuario_nome == f"{usuario_admin.nome} via guardi"


def test_matriz_com_nome(db_session):
    g1 = Cliente(id=1, nome="Grupo X")
    g2 = Cliente(id=2, nome="Grupo Y")
    db_session.add_all([g1, g2])
    db_session.commit()
    e = Empresa(nome="Filial", cgc="11222333000199", cliente=1)
    db_session.add(e)
    db_session.commit()
    e.cliente = 2
    db_session.commit()
    alt = _alterados(db_session, "empresa")
    assert len(alt) == 1
    assert alt[0].alteracoes["cliente"] == [{"id": 1, "nome": "Grupo X"},
                                            {"id": 2, "nome": "Grupo Y"}]
    criado = [h for h in _linhas(db_session, "empresa") if h.acao == "criado"][0]
    assert criado.alteracoes["cliente"] == [None, {"id": 1, "nome": "Grupo X"}]


def test_suprimir_exclusao_nao_gera_excluido(db_session):
    from app.models.historico_eventos import suprimir_exclusao
    c = _cliente(db_session)
    suprimir_exclusao(db_session, "cliente", c.id)
    db_session.delete(c)
    db_session.commit()
    assert [h for h in _linhas(db_session) if h.acao == "excluido"] == []


def test_enfileirar_manual_grava_como_veio(db_session):
    from app.models.historico_eventos import enfileirar_manual
    enfileirar_manual(db_session, "cliente", 99, "unificado", {"absorvido": [None, {"id": 5}]})
    db_session.commit()
    h = _linhas(db_session)[0]
    assert (h.cadastro_id, h.acao, h.alteracoes) == (99, "unificado", {"absorvido": [None, {"id": 5}]})


def test_rollback_de_savepoint_preserva_pendentes_externos(db_session):
    c = _cliente(db_session)
    c.endereco = "Rua Externa"
    db_session.flush()
    sp = db_session.begin_nested()
    c.bairro = "Interno"
    db_session.flush()
    sp.rollback()
    db_session.commit()
    alt = _alterados(db_session)
    assert len(alt) == 1
    assert "endereco" in alt[0].alteracoes


def test_enfileirar_manual_nao_colide_apos_del(db_session):
    from app.models.historico_eventos import CHAVE_PENDENTES, enfileirar_manual
    enfileirar_manual(db_session, "cliente", 1, "unificado", {"a": [1, None]})
    enfileirar_manual(db_session, "cliente", 1, "unificado", {"b": [1, None]})
    del db_session.info[CHAVE_PENDENTES][next(iter(db_session.info[CHAVE_PENDENTES]))]
    enfileirar_manual(db_session, "cliente", 1, "unificado", {"c": [1, None]})
    assert len(db_session.info[CHAVE_PENDENTES]) == 2
    db_session.rollback()


def test_enfileirar_manual_com_sufixo_de_origem(db_session):
    from app.models.historico_eventos import enfileirar_manual
    definir_contexto(db_session, None, lambda: "Script X")
    enfileirar_manual(db_session, "cliente", 9, "unificado", {"a": [1, None]},
                      sufixo_origem=" (absorveu #3)")
    db_session.commit()
    assert _linhas(db_session)[0].origem == "Script X (absorveu #3)"


def test_origem_callable_vazia_cai_em_desconhecida(db_session):
    definir_contexto(db_session, None, lambda: "")
    _cliente(db_session)
    assert _linhas(db_session)[0].origem == "desconhecida"
    definir_contexto(db_session, None, lambda: None)
    _cliente(db_session, nome="Outro")
    assert _linhas(db_session)[-1].origem == "desconhecida"


def test_definir_origem_mantem_usuario(db_session, usuario_admin):
    from app.models.historico_eventos import definir_origem
    definir_contexto(db_session, usuario_admin, "Tela")
    definir_origem(db_session, "Proposta 1")
    _cliente(db_session)
    h = _linhas(db_session)[0]
    assert h.origem == "Proposta 1"
    assert h.usuario == usuario_admin.id
    assert h.usuario_nome == usuario_admin.nome


def test_excluido_de_empresa_resolve_matriz(db_session):
    db_session.add(Cliente(id=1, nome="Grupo X"))
    db_session.commit()
    e = Empresa(nome="Filial", cgc="11222333000199", cliente=1)
    db_session.add(e)
    db_session.commit()
    eid = e.id
    db_session.delete(e)
    db_session.commit()
    exc = [h for h in _linhas(db_session, "empresa") if h.acao == "excluido"][0]
    assert exc.cadastro_id == eid
    assert exc.alteracoes["cliente"] == [{"id": 1, "nome": "Grupo X"}, None]


def test_release_de_savepoint_nao_grava_antes_da_transacao_externa(db_session):
    """Liberar um savepoint dispara `before_commit`; so o commit de fora grava."""
    c = _cliente(db_session)
    with db_session.begin_nested():
        c.endereco = "Rua Interna"
    c.bairro = "Centro"
    db_session.commit()
    alt = _alterados(db_session)
    assert len(alt) == 1
    assert set(alt[0].alteracoes) == {"endereco", "bairro"}


def test_usuario_nome_longo_e_truncado(db_session):
    from types import SimpleNamespace
    definir_contexto(db_session, SimpleNamespace(id=None, nome="N" * 300), "O" * 300)
    _cliente(db_session)
    h = _linhas(db_session)[0]
    assert len(h.usuario_nome) <= 255
    assert len(h.origem) <= 255
