from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status as http_status, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models import Usuario, Caixa, Ordem, Fase, Proposta, NotaFiscal, LogOS, EquipamentoCliente, Foto
from app.core import os_workflow as wf
from app.core import fluxo_modulo
from app.core.caixa import cliente_unico, contar_outros, principal_valido
from app.core import proposta_servico
from app.core import storage
from app.core.proposta_caixa import conferir as conferir_proposta
from app.core.separar_caixa import motivo_recusa as motivo_recusa_separar, principal_apos
from app.api.deps import ADMIN, CANCELA_CAIXA_QUALQUER_FASE, get_current_usuario, require_funcao, via_agente
from app.api.cadastros_common import excluir_protegido
from app.schemas.caixas import (
    CaixaCreate, CaixaUpdate, CaixaOut, CaixaDetalhe, CaixaPage, VincularOrdemIn,
    CaixaQuadroItem, QuadroCaixaColuna,
)
from app.schemas.caixa_acoes import CaixaAvancarIn, CaixaCancelarIn, CaixaSepararIn, CaixaTrocarPropostaIn
from app.schemas.proposta import PropostaOut
from app.api.ordens_acoes import registrar_log, exige_funcao_da_fase, agora, espelhar_calibracao
from app.api.espelhamento import agendar_espelhamento_caixa
from app.api.growthhs_cards import agendar_card_caixa

router = APIRouter(prefix="/caixas", tags=["caixas"])

_escrita = require_funcao("Expedição", "Administrador")
# Espelhado em `podeTrocarPropostaCaixa` (frontend/src/auth/roles.ts).
_trocar_proposta = require_funcao("Comercial Pós-Vendas", "Administrador")


def sincronizar_principal(db: Session, cx: Caixa) -> None:
    """Se a caixa tem exatamente 1 cliente ativo, ele vira o principal.
    0 ou 2+ clientes: nao mexe (2+ e escolha manual no avanco)."""
    clientes = [c for (c,) in db.query(Ordem.cliente)
                .filter(Ordem.caixa == cx.id, Ordem.fase.in_(wf.ATIVAS)).all()]
    unico = cliente_unico(clientes)
    if unico is not None:
        cx.cliente_principal = unico


def _get_caixa(db: Session, caixa_id: int) -> Caixa:
    cx = db.query(Caixa).filter(Caixa.id == caixa_id).first()
    if cx is None:
        raise HTTPException(status_code=404, detail="caixa não encontrada")
    return cx


@router.get("", response_model=CaixaPage)
def listar(
    q: str | None = None,
    incluir_concluidas: bool = False,
    offset: int = 0,
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_usuario),
):
    query = db.query(Caixa)
    if q:
        if q.strip().isdigit():
            query = query.filter(Caixa.id == int(q.strip()))
        else:
            query = query.filter(Caixa.obs.ilike(f"%{q.strip()}%"))
    if not incluir_concluidas:
        # Oculta caixas "concluidas": tem OS e nenhuma ativa (todas terminais).
        # Mantem visiveis as vazias e as que tem ao menos uma OS ativa.
        tem_ativa = db.query(Ordem.id).filter(
            Ordem.caixa == Caixa.id, Ordem.fase.in_(wf.ATIVAS)
        ).exists()
        sem_ordens = ~db.query(Ordem.id).filter(Ordem.caixa == Caixa.id).exists()
        query = query.filter(or_(tem_ativa, sem_ordens))
    total = query.count()
    items = query.order_by(Caixa.id.desc()).offset(offset).limit(limit).all()
    return CaixaPage(items=[CaixaOut.model_validate(c) for c in items], total=total)


@router.get("/quadro", response_model=list[QuadroCaixaColuna])
def quadro_caixas(cliente: int | None = None, db: Session = Depends(get_db),
                  _: Usuario = Depends(get_current_usuario)):
    fases_ids = list(wf.ATIVAS)
    fases = {f.id: f for f in db.query(Fase).filter(Fase.id.in_(fases_ids)).all()}
    colunas = []
    for fid in fases_ids:
        q = db.query(Caixa).filter(Caixa.fase == fid)
        caixas = q.order_by(Caixa.id.desc()).all()
        itens = []
        for cx in caixas:
            ativas = [o for o in cx.ordens if wf.eh_ativa(o.fase)]
            if cliente is not None and not any(o.cliente == cliente for o in ativas):
                continue
            prontos = sum(1 for o in ativas if o.desfecho_lab in wf.DESFECHOS_TERMINAIS)
            clientes_ids = [o.cliente for o in ativas]
            pid = principal_valido(cx.cliente_principal, clientes_ids)
            if pid is not None:
                principal_nome = cx.cliente_principal_nome
            else:
                principal_nome = next((o.cliente_nome for o in ativas), None)
            outros = contar_outros(clientes_ids)
            itens.append(CaixaQuadroItem(
                id=cx.id, cliente_nome=principal_nome, cliente_principal_nome=principal_nome,
                total_os=len(ativas), prontos=prontos, pendentes=len(ativas) - prontos,
                outros_clientes=outros, modulo=fluxo_modulo.rotulo_modulo(ativas)))
        f = fases.get(fid)
        colunas.append(QuadroCaixaColuna(
            fase=fid, descricao=f.descricao if f else str(fid),
            cor=f.cor if f else "888", total=len(itens), caixas=itens))
    return colunas


@router.get("/{caixa_id}/proposta", response_model=PropostaOut)
def proposta_da_caixa(caixa_id: int, db: Session = Depends(get_db),
                      _: Usuario = Depends(get_current_usuario)):
    """Proposta comercial da caixa, para o bloco do Financeiro na tela da caixa.

    A caixa guarda so `numero_proposta` (gravado pelo inbound do GrowthHS ao marcar
    "Ganho"); aqui resolvemos numero -> Proposta e devolvemos o mesmo `PropostaOut`
    da tela de Propostas — com cliente, documento e total ja calculados. Numero de
    proposta que nao existe aqui (legado do CRM) e 404, nao erro: o frontend apenas
    nao desenha o bloco."""
    cx = _get_caixa(db, caixa_id)
    if cx.numero_proposta is None:
        raise HTTPException(status_code=404, detail="caixa sem proposta")
    # Inclui a desabilitada de proposito: o bloco a mostra marcada, sem acao de
    # faturar. Some so quando o numero nao existe aqui (legado do CRM).
    proposta = db.query(Proposta).filter(Proposta.numero == cx.numero_proposta).first()
    if proposta is None:
        raise HTTPException(status_code=404, detail="proposta não encontrada")
    return proposta_servico.montar_saida(db, proposta)


@router.put("/{caixa_id}/proposta", response_model=CaixaDetalhe)
def trocar_proposta(caixa_id: int, dados: CaixaTrocarPropostaIn,
                    background_tasks: BackgroundTasks,
                    db: Session = Depends(get_db),
                    usuario: Usuario = Depends(_trocar_proposta)):
    """Corrige o numero da proposta da caixa — erro de digitacao no card do GrowthHS.

    So ate Preparando Retorno (7): depois dela o card do TaskHS pode estar numa lista
    que o GestorHS nao conhece (209/210), e reespelhar pela fase o arrastaria de volta.
    A trava de cliente e' a de `core.proposta_caixa`, a mesma do script
    `corrigir_proposta_caixa`. Nao desfaz faturamento nem corrige o card do GrowthHS:
    um novo Ganho la regrava o numero errado."""
    cx = _get_caixa(db, caixa_id)
    aplicar_troca_proposta(db, cx, dados.numero, usuario, background_tasks)
    return cx


def aplicar_troca_proposta(db: Session, cx: Caixa, numero: int, usuario: Usuario | None,
                           background_tasks: BackgroundTasks,
                           origem: str | None = None) -> bool:
    """Miolo da troca do numero da proposta, compartilhado pela tela
    (`PUT /caixas/{id}/proposta`) e pelo inbound do GrowthHS. Devolve se mudou.

    `origem` vai entre parenteses no fim do log (ex.: "via GrowthHS: card #88").
    As mensagens das recusas aparecem cruas no toast do GrowthHS."""
    # `ATIVAS` e' exatamente a janela 4 -> 7 (inclui o Financeiro 10).
    if cx.fase not in wf.ATIVAS:
        raise HTTPException(status_code=409,
                            detail="a proposta só pode ser trocada até Preparando Retorno")
    if cx.numero_proposta == numero:
        return False
    proposta = db.query(Proposta).filter(Proposta.numero == numero).first()
    if proposta is None:
        raise HTTPException(status_code=404, detail=f"proposta #{numero} não encontrada")
    motivo = conferir_proposta(cx, proposta)
    if motivo:
        raise HTTPException(status_code=422, detail=motivo)
    anterior = cx.numero_proposta
    cx.numero_proposta = numero
    de = f"#{anterior}" if anterior is not None else "(nenhuma)"
    texto = f"Caixa #{cx.id}: proposta {de} -> #{numero}"
    if origem:
        texto = f"{texto} ({origem})"
    for o in _ordens_ativas(cx):
        registrar_log(db, o, usuario, texto)
    db.commit()
    db.refresh(cx)
    agendar_espelhamento_caixa(db, background_tasks, cx)
    return True
    proposta = db.query(Proposta).filter(Proposta.numero == dados.numero).first()
    if proposta is None:
        raise HTTPException(status_code=404, detail=f"proposta {dados.numero} não encontrada")
    motivo = conferir_proposta(cx, proposta)
    if motivo:
        raise HTTPException(status_code=422, detail=motivo)
    anterior = cx.numero_proposta
    cx.numero_proposta = dados.numero
    de = f"#{anterior}" if anterior is not None else "(nenhuma)"
    for o in _ordens_ativas(cx):
        registrar_log(db, o, usuario, f"Caixa #{cx.id}: proposta {de} -> #{dados.numero}")
    db.commit()
    db.refresh(cx)
    agendar_espelhamento_caixa(db, background_tasks, cx)
    return cx


@router.get("/{caixa_id}", response_model=CaixaDetalhe)
def obter(caixa_id: int, db: Session = Depends(get_db), _: Usuario = Depends(get_current_usuario)):
    return _get_caixa(db, caixa_id)


@router.post("", response_model=CaixaOut, status_code=http_status.HTTP_201_CREATED)
def criar(dados: CaixaCreate, db: Session = Depends(get_db), _: Usuario = Depends(_escrita)):
    cx = Caixa(data=date.today(), obs=dados.obs)
    db.add(cx)
    db.commit()
    db.refresh(cx)
    return cx


@router.patch("/{caixa_id}", response_model=CaixaOut)
def atualizar(caixa_id: int, dados: CaixaUpdate, db: Session = Depends(get_db), _: Usuario = Depends(_escrita)):
    cx = _get_caixa(db, caixa_id)
    for chave, valor in dados.model_dump(exclude_unset=True).items():
        setattr(cx, chave, valor)
    db.commit()
    db.refresh(cx)
    return cx


@router.delete("/{caixa_id}", status_code=http_status.HTTP_204_NO_CONTENT)
def excluir(caixa_id: int, db: Session = Depends(get_db), _: Usuario = Depends(_escrita)):
    cx = _get_caixa(db, caixa_id)
    if cx.ordens:
        raise HTTPException(status_code=409, detail="caixa possui OS vinculadas")
    excluir_protegido(db, cx)


@router.post("/{caixa_id}/ordens", response_model=CaixaDetalhe)
def vincular_ordem(
    caixa_id: int,
    dados: VincularOrdemIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(_escrita),
):
    cx = _get_caixa(db, caixa_id)
    ordem = db.query(Ordem).filter(Ordem.id == dados.ordem_id).first()
    if ordem is None:
        raise HTTPException(status_code=404, detail="OS não encontrada")
    origem_id = ordem.caixa  # captura ANTES de reatribuir, para ressincronizar a caixa de origem
    ordem.caixa = cx.id  # vincula/move (multi-cliente permitido; principal define as integracoes)
    db.flush()
    sincronizar_principal(db, cx)
    if origem_id is not None and origem_id != cx.id:
        origem = db.get(Caixa, origem_id)
        if origem is not None:
            sincronizar_principal(db, origem)
    registrar_log(db, ordem, usuario, f"OS vinculada à caixa #{cx.id}")
    db.commit()
    db.refresh(cx)
    return cx


@router.post("/{caixa_id}/separar", response_model=CaixaDetalhe,
             status_code=http_status.HTTP_201_CREATED)
def separar_caixa(
    caixa_id: int,
    dados: CaixaSepararIn,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(_escrita),
):
    """Tira as OS indicadas desta caixa e as poe numa caixa NOVA, na MESMA fase.

    Para aparelhos de clientes diferentes que chegaram juntos: cada um precisa do
    proprio card no TaskHS e no CRM, e mover para caixa nova pelo "Mover" faria a OS
    recomecar do Recebido. A OS leva tudo o que ja tem (calibracao, certificado,
    fotos, desfecho). Regra em `core/separar_caixa.py`.

    O card da caixa ORIGINAL no GrowthHS nao perde os aparelhos: o CRM e'
    create-or-return por (source, external_id) e nao atualiza card existente — a
    tela avisa para tirar a mao.
    """
    cx = _get_caixa(db, caixa_id)
    ativas = _ordens_ativas(cx)
    pedidas = set(dados.ordens)
    ficam = [o for o in ativas if o.id not in pedidas]
    movidas = [o for o in ativas if o.id in pedidas]
    recusa = motivo_recusa_separar(
        cx.fase, [o.id for o in ativas], dados.ordens,
        so_modulo_fica=fluxo_modulo.caixa_pula_posvendas(ficam),
        so_modulo_sai=fluxo_modulo.caixa_pula_posvendas(movidas))
    if recusa is not None:
        raise HTTPException(status_code=recusa[0], detail=recusa[1])
    por_id = {o.id: o for o in ativas}
    movidas = [por_id[oid] for oid in dados.ordens]  # na ordem pedida (a 1a da o nome)
    principal_original = cx.cliente_principal
    nova = Caixa(data=cx.data, fase=cx.fase, obs=movidas[0].cliente_nome or cx.obs)
    db.add(nova)
    db.flush()
    for o in movidas:
        o.caixa = nova.id
    db.flush()
    db.expire(cx, ["ordens"])
    nova.cliente_principal = principal_apos(principal_original, [o.cliente for o in movidas])
    cx.cliente_principal = principal_apos(principal_original, [o.cliente for o in ficam])
    for o in movidas:
        registrar_log(db, o, usuario,
                      f"OS separada da caixa #{cx.id} para a caixa nova #{nova.id} (mesma fase)")
    lista = ", ".join(f"#{o.id}" for o in movidas)
    for o in cx.ordens:
        if wf.eh_ativa(o.fase):
            registrar_log(db, o, usuario, f"OS {lista} separada(s) desta caixa para a caixa nova #{nova.id}")
    db.commit()
    db.refresh(cx)
    db.refresh(nova)
    agendar_espelhamento_caixa(db, background_tasks, cx)
    agendar_espelhamento_caixa(db, background_tasks, nova)
    if wf.posicao(nova.fase) > wf.posicao(wf.FASE_LABORATORIO):
        agendar_card_caixa(db, background_tasks, nova)
    return nova


@router.delete("/{caixa_id}/ordens/{ordem_id}", status_code=http_status.HTTP_204_NO_CONTENT)
def desvincular_ordem(
    caixa_id: int,
    ordem_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(_escrita),
):
    """Desvincular deixaria a OS SEM CAIXA — e OS sem caixa nao anda.

    Quem avanca de fase e' a caixa, nao a OS. Uma OS solta fica parada na fase em
    que estava para sempre, sem aparecer em caixa nenhuma e sem botao que a
    resgate: em 24/08/2026 havia quatro assim, a mais antiga travada ha um mes.
    Para tirar a OS desta caixa, MOVA para outra (`POST /caixas/{id}/ordens`).
    """
    raise HTTPException(
        status_code=409,
        detail="a OS não pode ficar sem caixa — mova para outra caixa em vez de remover",
    )


def _ordens_ativas(cx: Caixa) -> list[Ordem]:
    return [o for o in cx.ordens if wf.eh_ativa(o.fase)]


def _tem_nota_fiscal(db: Session, cx: Caixa, ativas: list[Ordem]) -> bool:
    """Aceita as DUAS fontes de proposito.

    A tabela `notas_fiscais` e' a fonte nova. A coluna legada entra porque caixa
    antiga com PDF e sem XML ficou fora do backfill da 0029 (`arquivo_xml` e'
    NOT NULL) — sem esse segundo termo ela travaria no Financeiro sem ter o que
    corrigir.
    """
    if db.query(NotaFiscal.id).filter(NotaFiscal.caixa == cx.id).first() is not None:
        return True
    return any(o.nota_fiscal for o in ativas)


def executar_avanco_caixa(db, cx, *, origem, destino, ativas, usuario, obs, cod_retorno,
                          background_tasks, sem_nota_fiscal: bool = False):
    """Aplica o efeito de avancar a caixa de `origem` para `destino` (fan-out por OS,
    log, espelhamento). Guards de entrada (funcao, pode_avancar, principal) ficam no chamador."""
    if origem == 7:  # Preparando -> Finalizada
        if not (cod_retorno and cod_retorno.strip()):
            raise HTTPException(status_code=422, detail="cod_retorno é obrigatório para finalizar")
    tem_nf = _tem_nota_fiscal(db, cx, ativas) if origem == 10 else False
    for o in ativas:
        if origem == wf.FASE_LABORATORIO:
            if o.desfecho_lab == wf.DESFECHO_CONCLUIDO:
                espelhar_calibracao(db, o)
        elif origem == 6:      # Pós-Vendas -> Financeiro
            o.aceite = True
            o.data_aceite = agora()
        elif origem == 10:     # Financeiro -> Preparando
            # `sem_nota_fiscal` so chega aqui como True se o chamador ja conferiu
            # que quem pediu e' Administrador (ver avancar_caixa).
            if not tem_nf and not sem_nota_fiscal:
                raise HTTPException(status_code=409, detail="anexe a nota fiscal da caixa antes de confirmar o pagamento")
            o.pago = True
            o.data_pagamento = agora()
        elif origem == 7:      # Preparando -> Finalizada
            o.cod_retorno = cod_retorno.strip()
            o.data_retorno = agora()
            o.situacao = "F"
        o.fase = destino
        texto = f"Caixa #{cx.id}: {origem} -> {destino}"
        if sem_nota_fiscal and origem == 10 and not tem_nf:
            texto = f"{texto} (sem nota fiscal, dispensada pelo Administrador)"
        if obs and obs.strip():
            texto = f"{texto} - {obs.strip()}"
        registrar_log(db, o, usuario, texto)
    cx.fase = destino
    db.commit()
    db.refresh(cx)
    agendar_espelhamento_caixa(db, background_tasks, cx)
    if origem == wf.FASE_LABORATORIO:
        agendar_card_caixa(db, background_tasks, cx)
    return cx


@router.post("/{caixa_id}/avancar", response_model=CaixaDetalhe)
def avancar_caixa(
    caixa_id: int,
    dados: CaixaAvancarIn,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_usuario),
):
    cx = _get_caixa(db, caixa_id)
    if cx.fase is None:
        raise HTTPException(status_code=409, detail="caixa sem fase ativa")
    exige_funcao_da_fase(db, usuario, cx.fase)
    origem = cx.fase
    ativas = _ordens_ativas(cx)
    # A caixa 100% Modulo sai do laboratorio direto para o Financeiro: o servico de
    # bancada dela nao passa pelo comercial. NAO e' o mesmo criterio que tira a caixa
    # do board do TaskHS/GrowthHS — aquele e' `caixa_de_modulo`, mais largo, e
    # reaproveita-lo aqui mandou 7 caixas de Phoebus+Modulo ao Financeiro sem aceite
    # em 18/09/2026. Recebe a lista JA filtrada: quem conta sao as OS ativas, as
    # mesmas que vao andar de fase logo abaixo.
    pula_posvendas = fluxo_modulo.caixa_pula_posvendas(ativas)
    destino = wf.proxima_fase(origem, pula_posvendas=pula_posvendas)

    ok, motivo = wf.pode_avancar_caixa(origem, [o.desfecho_lab for o in ativas],
                                       pula_posvendas=pula_posvendas)
    if not ok:
        raise HTTPException(status_code=409, detail=motivo)

    if origem == wf.FASE_RECEBIDO:
        clientes_distintos = {o.cliente for o in ativas}
        if dados.cliente_principal is not None:
            if dados.cliente_principal not in clientes_distintos:
                raise HTTPException(status_code=409, detail="cliente principal deve ser um cliente da caixa")
            cx.cliente_principal = dados.cliente_principal
        if cx.cliente_principal is None:
            if len(clientes_distintos) == 1:
                cx.cliente_principal = next(iter(clientes_distintos))
            elif len(clientes_distintos) > 1:
                raise HTTPException(status_code=409, detail="defina o cliente principal antes de avancar")

    # Pelo Guardi, nunca sem nota — nem com dono Administrador.
    if dados.sem_nota_fiscal and via_agente(usuario):
        raise HTTPException(status_code=403, detail="Avançar sem a nota fiscal não é permitido para o agente")
    if dados.sem_nota_fiscal and usuario.funcao != ADMIN:
        raise HTTPException(status_code=403, detail="só o Administrador pode avançar sem a nota fiscal")

    return executar_avanco_caixa(db, cx, origem=origem, destino=destino, ativas=ativas,
                                 usuario=usuario, obs=dados.obs, cod_retorno=dados.cod_retorno,
                                 background_tasks=background_tasks,
                                 sem_nota_fiscal=dados.sem_nota_fiscal)


@router.post("/{caixa_id}/cancelar", response_model=CaixaDetalhe)
def cancelar_caixa(
    caixa_id: int,
    dados: CaixaCancelarIn,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_usuario),
):
    cx = _get_caixa(db, caixa_id)
    if cx.fase is None:
        raise HTTPException(status_code=409, detail="caixa sem fase ativa")
    if not (usuario.funcao in CANCELA_CAIXA_QUALQUER_FASE and wf.eh_ativa(cx.fase)):
        exige_funcao_da_fase(db, usuario, cx.fase)
    origem = cx.fase
    for o in _ordens_ativas(cx):
        o.fase = wf.FASE_CANCELADA
        o.situacao = "C"
        registrar_log(db, o, usuario, f"Caixa #{cx.id} cancelada: {dados.motivo}")
    cx.fase = None
    db.commit()
    db.refresh(cx)
    agendar_espelhamento_caixa(db, background_tasks, cx, origem=origem, arquivado=True)
    return cx


# Campos de CADASTRO que a OS nova herda da antiga. Todo o resto (datas, calibracao,
# certificado, nota, aceite, pagamento, codigos de envio/retorno, desfecho) e' do
# PROCESSO e recomeca do zero — herdar isso afirmaria trabalho que nao foi feito.
_HERDA_DA_OS = ("cliente", "equipamento_cliente", "tipo_servico", "tipo_calibragem",
                "condicao_chegada", "checklist", "pilhas", "sopradores", "acessorios",
                "garantia", "obs")


def _os_para_reabrir(db: Session, cx: Caixa) -> list[Ordem]:
    """As OS da caixa encerrada que voltam na caixa nova.

    Caixa finalizada: as que chegaram na 8 (a cancelada avulsa fica de fora).
    Caixa cancelada: todas estao na 9, entao quem separa a OS cancelada SOZINHA
    (aberta por engano) e' o log que so `POST /ordens/{id}/cancelar` grava.
    Um aparelho por OS nova, mesmo que tenha aparecido duas vezes na caixa.
    """
    if cx.fase == wf.FASE_FINALIZADA:
        candidatas = [o for o in cx.ordens if o.fase == wf.FASE_FINALIZADA]
    else:
        canceladas = [o for o in cx.ordens if o.fase == wf.FASE_CANCELADA]
        ids = [o.id for o in canceladas]
        avulsas = {os_id for (os_id,) in db.query(LogOS.os).filter(
            LogOS.os.in_(ids), LogOS.texto.like("OS cancelada:%")).all()} if ids else set()
        candidatas = [o for o in canceladas if o.id not in avulsas]
    vistos: set[int] = set()
    saida = []
    for o in sorted(candidatas, key=lambda o: o.id):
        if o.equipamento_cliente is not None and o.equipamento_cliente in vistos:
            continue
        vistos.add(o.equipamento_cliente)
        saida.append(o)
    return saida


@router.post("/{caixa_id}/reabrir", response_model=CaixaDetalhe,
             status_code=http_status.HTTP_201_CREATED)
def reabrir_caixa(
    caixa_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(_escrita),
):
    """Reabre uma caixa encerrada (finalizada ou cancelada) como uma caixa NOVA.

    A caixa antiga fica intacta, como historico — o numero da caixa e' o id, e
    "reabrir" no mesmo numero desfaria o rastro (e o card) do ciclo encerrado.
    A nova nasce no Recebido com uma OS por aparelho, herdando so o cadastro
    (`_HERDA_DA_OS`). Mesma funcao de quem abre OS (`podeAbrirOS` no frontend).
    """
    cx = _get_caixa(db, caixa_id)
    if cx.fase is not None and cx.fase != wf.FASE_FINALIZADA:
        raise HTTPException(status_code=409,
                            detail="só caixa finalizada ou cancelada pode ser reaberta")
    antigas = _os_para_reabrir(db, cx)
    if not antigas:
        raise HTTPException(status_code=409, detail="caixa sem OS para reabrir")
    eqs = [o.equipamento_cliente for o in antigas if o.equipamento_cliente is not None]
    ocupadas = (db.query(Ordem).filter(Ordem.equipamento_cliente.in_(eqs),
                                       Ordem.fase.in_(wf.ATIVAS)).all() if eqs else [])
    if ocupadas:
        lista = ", ".join(f"#{o.id} (caixa #{o.caixa})" for o in ocupadas)
        raise HTTPException(status_code=409,
                            detail=f"aparelho já possui OS ativa: {lista}")
    nova = Caixa(data=date.today(), obs=cx.obs, fase=wf.FASE_RECEBIDO,
                 cliente_principal=cx.cliente_principal)
    db.add(nova)
    db.flush()
    copiados: list[tuple[str, str]] = []  # (subdir, basename) a desfazer se o commit cair
    try:
        _criar_os_reabertas(db, cx, nova, antigas, usuario, copiados)
        sincronizar_principal(db, nova)
        db.commit()
    except Exception:
        db.rollback()
        for subdir, nome in copiados:
            storage.remover_arquivo(subdir, nome)
        raise
    db.refresh(nova)
    agendar_espelhamento_caixa(db, background_tasks, nova)
    return nova


def _criar_os_reabertas(db: Session, cx: Caixa, nova: Caixa, antigas: list[Ordem],
                        usuario: Usuario, copiados: list[tuple[str, str]]) -> None:
    for velha in antigas:
        o = Ordem(**{c: getattr(velha, c) for c in _HERDA_DA_OS},
                  fase=wf.FASE_RECEBIDO, situacao="E", recebido=True,
                  data_chegada=agora(), caixa=nova.id)
        db.add(o)
        db.flush()
        if o.equipamento_cliente is not None:
            ec = db.get(EquipamentoCliente, o.equipamento_cliente)
            if ec is not None:
                ec.os_atual = o.id
        registrar_log(db, o, usuario,
                      f"OS aberta — Recebido (reabertura da caixa #{cx.id}, OS #{velha.id})")
        registrar_log(db, velha, usuario, f"Caixa reaberta como caixa #{nova.id} (OS #{o.id})")
        # As fotos da chegada sao do aparelho, que e' o mesmo: voltam como COPIA
        # (arquivo novo em os/{nova}), para excluir uma nao apagar a outra.
        fotos = db.query(Foto).filter(Foto.os == velha.id).order_by(Foto.id).all()
        for f in fotos:
            if not f.arquivo:
                continue
            nome = storage.copiar_arquivo(f"os/{velha.id}", f.arquivo, f"os/{o.id}")
            if nome is None:  # registro sem arquivo em disco: copiar daria foto quebrada
                continue
            copiados.append((f"os/{o.id}", nome))
            db.add(Foto(os=o.id, cliente=f.cliente, codigo=f.codigo, cor=f.cor, tipo=f.tipo,
                        posicao=f.posicao, arquivo=nome, legenda=f.legenda))
