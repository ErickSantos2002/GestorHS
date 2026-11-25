"""Gancho de sessao do historico de cadastro (Cliente/Empresa).

Registrado UMA vez na classe `Session`, vale para toda sessao: API, scripts e testes.
O `before_flush` acumula o diff em `session.info` (um pendente por objeto) e o
`before_commit` grava uma linha de `CadastroHistorico` por cadastro por TRANSACAO —
varios flushes da mesma requisicao viram um cartao so. Rollback descarta o acumulado.

O nucleo puro (campos, normalizacao, diff) esta em `app/core/historico_cadastro.py`.
"""
from typing import Callable

from sqlalchemy import event, func, inspect as sa_inspect, update
from sqlalchemy.orm import Session

from app.core.historico_cadastro import campos_monitorados, diff, normalizar, snapshot, tipo_de
from app.models.cadastro_historico import CadastroHistorico
from app.models.cliente import Cliente
from app.models.empresa import Empresa

CHAVE_CTX = "historico_ctx"
CHAVE_PENDENTES = "historico_pendentes"
CHAVE_SUPRIMIR = "historico_suprimir"
CHAVE_SEQ = "historico_seq"
ORIGEM_PADRAO = "desconhecida"
LIMITE_TEXTO = 255  # String(255) de `origem` e `usuario_nome`: o Postgres recusa o excesso

Origem = str | Callable[[], str]


# --------------------------------------------------------------------------- contexto

def definir_contexto(db: Session, usuario, origem: Origem) -> None:
    """Declara quem e por onde. O contexto sobrevive ao commit: cada rota redeclara o seu."""
    if usuario is None:
        uid, nome = None, None
    else:
        uid = usuario.id
        bot = getattr(usuario, "via_agente", None)  # deps.via_agente criaria ciclo de import
        nome = f"{usuario.nome} via {bot}" if bot else usuario.nome
    db.info[CHAVE_CTX] = {"usuario": uid, "usuario_nome": nome, "origem": origem}


def definir_origem(db: Session, origem: Origem) -> None:
    """Troca so a origem, mantendo o usuario ja declarado (ou nenhum)."""
    ctx = db.info.get(CHAVE_CTX) or {"usuario": None, "usuario_nome": None}
    db.info[CHAVE_CTX] = {**ctx, "origem": origem}


def marcar_unificacao(db: Session, sobrevivente_id: int, absorvido: Cliente) -> None:
    """O historico do absorvido passa ao sobrevivente, o `excluido` dele some e o
    sobrevivente ganha um `unificado` com o cadastro absorvido como `[valor, None]`."""
    # Uma instrucao so: reaponta e marca de onde veio. `absorvido_de` ja preenchido veio
    # de uma unificacao anterior (cadeia) e o `coalesce` o mantem como estava.
    H = CadastroHistorico
    db.execute(update(H)
               .where(H.tipo == "cliente", H.cadastro_id == absorvido.id)
               .values(cadastro_id=sobrevivente_id,
                       absorvido_de=func.coalesce(H.absorvido_de, absorvido.id)))
    suprimir_exclusao(db, "cliente", absorvido.id)
    alteracoes = {c: [v, None] for c, v in snapshot(absorvido).items() if v is not None}
    enfileirar_manual(db, "cliente", sobrevivente_id, "unificado", alteracoes,
                      sufixo_origem=f" (absorveu #{absorvido.id} \u2014 {absorvido.nome})",
                      absorvido_de=absorvido.id)


def suprimir_exclusao(db: Session, tipo: str, cadastro_id: int) -> None:
    """O `excluido` deste cadastro nao e' gravado nesta transacao."""
    db.info.setdefault(CHAVE_SUPRIMIR, set()).add((tipo, cadastro_id))


def enfileirar_manual(db: Session, tipo: str, cadastro_id: int, acao: str,
                      alteracoes: dict, sufixo_origem: str = "",
                      absorvido_de: int | None = None) -> None:
    """Pendente pronto, gravado como veio no proximo commit (sem diff, sem objeto).
    `sufixo_origem` e' acrescentado a origem do contexto so nesta linha."""
    seq = db.info[CHAVE_SEQ] = db.info.get(CHAVE_SEQ, 0) + 1
    _pendentes(db)[("manual", seq, tipo, cadastro_id)] = {
        "acao": acao, "tipo": tipo, "cadastro_id": cadastro_id, "alteracoes": alteracoes,
        "sufixo_origem": sufixo_origem, "absorvido_de": absorvido_de,
    }


# --------------------------------------------------------------------------- acumulo

def _ligar_active_history() -> None:
    """Apos o commit os atributos expiram, e um `set` sobre atributo expirado NAO carrega o
    valor antigo: `load_history()` voltaria sem `deleted` e o `antes` se perderia.
    `active_history=True` faz o `set` carregar o valor do banco antes de trocar."""
    def _nada(target, value, oldvalue, initiator):
        pass
    for modelo in (Cliente, Empresa):
        for campo in campos_monitorados(modelo):
            event.listen(getattr(modelo, campo), "set", _nada,
                         active_history=True)


_ligar_active_history()


def _pendentes(session: Session) -> dict:
    return session.info.setdefault(CHAVE_PENDENTES, {})


def _limpar(session: Session) -> None:
    session.info.pop(CHAVE_PENDENTES, None)
    session.info.pop(CHAVE_SUPRIMIR, None)


def _acumular_alteracao(pendente: dict, obj) -> None:
    estado = sa_inspect(obj)
    for campo in campos_monitorados(type(obj)):
        hist = estado.attrs[campo].load_history()
        if not hist.has_changes():
            continue
        pendente["antes"].setdefault(campo, hist.deleted[0] if hist.deleted else None)
        pendente["depois"][campo] = hist.added[0] if hist.added else None


@event.listens_for(Session, "before_flush")
def _antes_do_flush(session: Session, flush_context, instances) -> None:
    pendentes = _pendentes(session)
    for obj in session.new:
        tipo = tipo_de(obj)
        if tipo:
            pendentes[id(obj)] = {"acao": "criado", "tipo": tipo, "obj": obj}
    for obj in session.dirty:
        tipo = tipo_de(obj)
        if not tipo:
            continue
        p = pendentes.get(id(obj))
        if p is None:
            p = pendentes[id(obj)] = {"acao": "alterado", "tipo": tipo, "obj": obj,
                                      "antes": {}, "depois": {}}
        if p["acao"] == "alterado":
            _acumular_alteracao(p, obj)
        # `criado`: o snapshot final e' tirado no commit, nada a acumular.
    for obj in session.deleted:
        tipo = tipo_de(obj)
        if not tipo:
            continue
        p = pendentes.get(id(obj))
        if p is not None and p["acao"] == "criado":
            del pendentes[id(obj)]  # nasceu e morreu na mesma transacao
            continue
        with session.no_autoflush:
            antes, cadastro_id = snapshot(obj), obj.id
        pendentes[id(obj)] = {"acao": "excluido", "tipo": tipo, "obj": obj,
                              "cadastro_id": cadastro_id, "antes": antes}


# --------------------------------------------------------------------------- gravacao

def _matriz(session: Session, cliente_id):
    if cliente_id is None:
        return None
    with session.no_autoflush:
        c = session.get(Cliente, cliente_id)
    return {"id": cliente_id, "nome": c.nome if c is not None else None}


def _montar(session: Session, p: dict) -> tuple[int, dict]:
    acao, obj = p["acao"], p.get("obj")
    if acao == "criado":
        alt = {c: [None, v] for c, v in snapshot(obj).items() if v is not None}
        cadastro_id = obj.id
    elif acao == "alterado":
        alt = diff(p["antes"], p["depois"])
        cadastro_id = obj.id
    else:  # excluido
        alt = {c: [v, None] for c, v in p["antes"].items() if v is not None}
        cadastro_id = p["cadastro_id"]
    if isinstance(obj, Empresa) and "cliente" in alt:
        alt["cliente"] = [_matriz(session, normalizar(x)) for x in alt["cliente"]]
    return cadastro_id, alt


@event.listens_for(Session, "before_commit")
def _antes_do_commit(session: Session) -> None:
    # Liberar um savepoint tambem dispara `before_commit`; quem grava e' so o commit da
    # transacao de fora — os pendentes do savepoint seguem acumulados ate la.
    if session.in_nested_transaction():
        return
    session.flush()  # o que ainda nao foi enviado passa pelo before_flush
    pendentes = session.info.get(CHAVE_PENDENTES) or {}
    suprimir = session.info.get(CHAVE_SUPRIMIR) or set()
    ctx = session.info.get(CHAVE_CTX) or {}
    origem = ctx.get("origem")
    linhas = []
    for p in pendentes.values():
        if "alteracoes" in p:  # enfileirado a mao
            cadastro_id, alt = p["cadastro_id"], p["alteracoes"]
        else:
            if p["acao"] == "excluido" and (p["tipo"], p["cadastro_id"]) in suprimir:
                continue
            cadastro_id, alt = _montar(session, p)
            if not alt:
                continue
        linhas.append((p["tipo"], cadastro_id, p["acao"], alt, p.get("sufixo_origem", ""),
                       p.get("absorvido_de")))
    _limpar(session)
    if not linhas:
        return
    if callable(origem):
        origem = origem()
    origem = origem or ORIGEM_PADRAO
    nome = ctx.get("usuario_nome")
    nome = nome[:LIMITE_TEXTO] if nome else nome
    for tipo, cadastro_id, acao, alt, sufixo, absorvido_de in linhas:
        session.add(CadastroHistorico(
            tipo=tipo, cadastro_id=cadastro_id, acao=acao, alteracoes=alt,
            origem=(origem + sufixo)[:LIMITE_TEXTO], usuario=ctx.get("usuario"),
            usuario_nome=nome, absorvido_de=absorvido_de,
        ))


@event.listens_for(Session, "after_soft_rollback")
def _apos_rollback(session: Session, previous_transaction) -> None:
    if previous_transaction.nested:  # savepoint desfeito: a transacao externa segue viva
        return
    _limpar(session)
