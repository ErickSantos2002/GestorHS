"""Endpoints REST de Propostas Técnicas: CRUD + PDF (atual e por versão) +
duplicar. Camada fina sobre `core/proposta_servico.py` (numeração, totais,
versionamento) e `core/proposta_pdf.py` (geração/arquivamento de PDF via
Playwright) — sem regra de negócio aqui, só orquestração HTTP.
"""
import logging
from contextlib import contextmanager
from datetime import date, datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from pydantic import ValidationError
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.historico_eventos import definir_contexto
from app.models import Usuario, Cliente, Empresa, Proposta, PropostaVersao, Caixa
from app.api.deps import get_current_usuario, require_funcao, via_agente
from app.api.espelhamento import agendar_espelhamento_caixa
from app.api.ordens_acoes import agora
from app.core import proposta_padrao
from app.core import proposta_servico as ps
from app.core import proposta_pdf
from app.core.os_workflow import FASE_FINANCEIRO
from app.core.busca import digitos_de_documento
from app.core.empresa import DocumentoInvalido
from app.core.empresa_servico import DocumentoDuplicado, MatrizInexistente
from app.integrations import tiny_client
from app.schemas.proposta import (
    PropostaCreate, PropostaUpdate, PropostaOut, PropostaListOut, PropostaVersaoOut,
    PropostaItemCreate, PropostaAparelhoCreate, DestinatarioBuscaOut, DestinatarioVinculoIn,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/propostas", tags=["propostas"])

# Quem pode criar/alterar/excluir/duplicar propostas.
_escrever = require_funcao("Comercial Pós-Vendas", "Administrador", "Financeiro")

# Quem pode marcar/desfazer a proposta como faturada. Desfazer era exclusivo do
# Administrador ate 04/09/2026; o Financeiro pediu para fazer os dois, ja que e'
# ele quem marca e quem descobre o engano.
_faturar_gate = require_funcao("Financeiro", "Administrador")
_desfaturar_gate = require_funcao("Financeiro", "Administrador")

# Quem pode devolver uma proposta desabilitada à circulação.
_reativar_gate = require_funcao("Administrador")


def _proposta_ou_404(db: Session, proposta_id: int, *, incluir_desabilitadas: bool = False) -> Proposta:
    """Busca a proposta. Por padrão ignora as desabilitadas — quem precisa delas
    (leitura, reativar) pede explicitamente."""
    query = db.query(Proposta).filter(Proposta.id == proposta_id)
    if not incluir_desabilitadas:
        query = query.filter(Proposta.is_deleted.is_(False))
    proposta = query.first()
    if proposta is None:
        raise HTTPException(status_code=404, detail="Proposta não encontrada")
    return proposta


def _para_escrita(db: Session, proposta_id: int) -> Proposta:
    """Proposta desabilitada existe e pode ser lida, mas não muda mais: editar,
    duplicar ou faturar é 409 até um Administrador reativá-la. 409 e não 404 de
    propósito — o registro está lá, o que falta é reativar."""
    proposta = _proposta_ou_404(db, proposta_id, incluir_desabilitadas=True)
    if proposta.is_deleted:
        raise HTTPException(status_code=409, detail="proposta desabilitada")
    return proposta


def _content_disposition(download: int, filename: str) -> str:
    tipo = "attachment" if download else "inline"
    return f'{tipo}; filename="{filename}"'


@contextmanager
def _erros_de_destinatario(db: Session):
    """Traduz as recusas do destinatario em HTTP, desfazendo o que o servico ja
    tinha escrito na sessao (cadastro editado, empresa nova)."""
    try:
        yield
    except (DocumentoInvalido, MatrizInexistente, ps.DestinatarioInvalido) as e:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(e))
    except ValidationError as e:
        db.rollback()
        raise HTTPException(status_code=422, detail=e.errors()[0]["msg"])
    except (DocumentoDuplicado, ps.DestinatarioInativo) as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))


def _tiny_seguro(empresa_id: int) -> None:
    """Envio best-effort: a proposta ja foi salva, entao falha aqui nao volta
    para a request (o BackgroundTask roda dentro dela no TestClient)."""
    try:
        tiny_client.sincronizar_empresa(empresa_id)
    except Exception:  # noqa: BLE001
        logger.exception("falha ao agendar a empresa %s no Tiny", empresa_id)


def _agendar_empresa_no_tiny(db: Session, background_tasks: BackgroundTasks, proposta) -> None:
    alvo = getattr(proposta, "empresa_para_tiny", None)
    if alvo is None or not tiny_client.integracao_ativa():
        return
    try:
        empresa = db.get(Empresa, alvo)
        if empresa is not None:
            empresa.tiny_status = "pendente"
            empresa.tiny_erro = None
            db.commit()
    except Exception:  # noqa: BLE001 - a proposta ja foi salva: marcar o estado
        # do Tiny nao pode virar 500 numa proposta que existe.
        logger.exception("falha ao marcar a empresa %s como pendente no Tiny", alvo)
        try:
            db.rollback()                 # deixa a sessao usavel no encerramento
        except Exception:  # noqa: BLE001 - pode nem haver transacao aberta
            pass
    background_tasks.add_task(_tiny_seguro, alvo)


def _tiny_cliente_seguro(cliente_id: int) -> None:
    """Envio best-effort do Cliente: a proposta ja foi salva."""
    try:
        tiny_client.sincronizar_cliente(cliente_id)
    except Exception:  # noqa: BLE001
        logger.exception("falha ao agendar o cliente %s no Tiny", cliente_id)


def _agendar_cliente_no_tiny(db: Session, background_tasks: BackgroundTasks, proposta) -> None:
    """Cliente destinatario de proposta precisa existir no Tiny (spec 23/09/2026).

    Decide pela proposta salva, nao por marcador do servico: assim criar,
    editar e DUPLICAR (que nao passa bloco `destinatario`) caem no mesmo lugar.
    So o destinatario conta — proposta para Empresa nao agenda a matriz dela.
    Cliente com `tiny_id` nao gasta chamada: "se ja existe, ignora".
    """
    if proposta.empresa is not None or proposta.cliente is None:
        return
    if not tiny_client.integracao_ativa():
        return
    try:
        cliente = db.get(Cliente, proposta.cliente)
        if cliente is None or cliente.tiny_id:
            return
        cliente.tiny_status = "pendente"
        cliente.tiny_erro = None
        db.commit()
    except Exception:  # noqa: BLE001 - a proposta ja foi salva
        logger.exception("falha ao marcar o cliente %s como pendente no Tiny", proposta.cliente)
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
    background_tasks.add_task(_tiny_cliente_seguro, proposta.cliente)


def _reespelhar_caixas_da_proposta(db: Session, background_tasks: BackgroundTasks, proposta) -> None:
    """Refaz o card do TaskHS das caixas que apontam para esta proposta, para a
    linha `FATURAR EM` acompanhar o faturamento. Best-effort, e SO a fase 10
    (Financeiro): na 6 a obs4 ainda nao aparece, e o sync manda o card para a
    lista da fase atual — numa caixa que o time ja moveu a mao (inclusive de 7 em
    diante, 209/210) reespelhar o arrastaria de volta."""
    try:
        caixas = db.query(Caixa).filter(
            Caixa.numero_proposta == proposta.numero,
            Caixa.fase == FASE_FINANCEIRO,
        ).all()
        for caixa in caixas:
            agendar_espelhamento_caixa(db, background_tasks, caixa)
    except Exception:
        logger.exception("falha ao reespelhar caixas da proposta %s no TaskHS", proposta.id)


def _agendar_faturamento_no_tiny(db: Session, background_tasks: BackgroundTasks, proposta) -> None:
    """O cadastro de faturamento (outro CNPJ) tambem precisa existir no Tiny.

    So cria ou adota: cadastro com `tiny_id` nao gasta chamada, e em `erro` fica
    como esta (recusa que nao muda sozinha). Independe de o faturamento ter mudado.
    """
    if not tiny_client.integracao_ativa():
        return
    alvos = ((Cliente, proposta.faturar_cliente, _tiny_cliente_seguro),
             (Empresa, proposta.faturar_empresa, _tiny_seguro))
    for modelo, alvo_id, seguro in alvos:
        if alvo_id is None:
            continue
        try:
            cadastro = db.get(modelo, alvo_id)
            if cadastro is None or cadastro.tiny_id or cadastro.tiny_status == "erro":
                continue
            cadastro.tiny_status = "pendente"
            cadastro.tiny_erro = None
            db.commit()
        except Exception:  # noqa: BLE001 - a proposta ja foi salva
            logger.exception("falha ao marcar o faturamento %s como pendente no Tiny", alvo_id)
            try:
                db.rollback()
            except Exception:  # noqa: BLE001
                pass
        background_tasks.add_task(seguro, alvo_id)


# ---------------------------------------------------------------------------
# Listar / criar
# ---------------------------------------------------------------------------

@router.get("", response_model=PropostaListOut)
def listar(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    q: str | None = None,
    incluir_desabilitadas: bool = False,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_usuario),
):
    query = db.query(Proposta)
    if not incluir_desabilitadas:
        query = query.filter(Proposta.is_deleted.is_(False))
    if q:
        qs = q.strip()
        termo = f"%{qs}%"
        filtros = [Cliente.nome.ilike(termo), Empresa.nome.ilike(termo)]
        digitos = digitos_de_documento(qs)
        # termo curto so' de digitos e' numero de proposta, nao documento
        if digitos and (not qs.isdigit() or len(digitos) >= 11):
            termo_doc = f"%{digitos}%"
            filtros += [Cliente.cgc.ilike(termo_doc), Cliente.cpf.ilike(termo_doc),
                        Empresa.cgc.ilike(termo_doc), Empresa.cpf.ilike(termo_doc)]
        if qs.isdigit():
            filtros.append(Proposta.numero == int(qs))
        query = (
            query.outerjoin(Cliente, Proposta.cliente == Cliente.id)
            .outerjoin(Empresa, Proposta.empresa == Empresa.id)
            .filter(or_(*filtros))
        )

    total = query.count()
    total_pages = (total + page_size - 1) // page_size
    itens = (
        query.order_by(Proposta.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PropostaListOut(
        items=[ps.montar_saida(db, p) for p in itens],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


_LIMITE_BUSCA = 20


@router.get("/destinatarios", response_model=list[DestinatarioBuscaOut])
def buscar_destinatarios(
    q: str = Query(..., min_length=2),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_usuario),
):
    """Busca unica do modal: Clientes e Empresas ATIVOS por nome ou documento.
    Lista vazia para um documento completo e' o que faz o modal oferecer
    "Cadastrar empresa"."""
    q = q.strip()
    if len(q) < 2:
        raise HTTPException(status_code=422, detail="termo de busca muito curto")
    termo = f"%{q}%"
    digitos = digitos_de_documento(q)

    def filtro(model):
        filtros = [model.nome.ilike(termo)]
        if digitos:
            filtros += [model.cgc.ilike(f"%{digitos}%"), model.cpf.ilike(f"%{digitos}%")]
        return or_(*filtros)

    clientes = (db.query(Cliente).filter(Cliente.ativo.is_(True), filtro(Cliente))
                .order_by(Cliente.nome).limit(_LIMITE_BUSCA).all())
    empresas = (db.query(Empresa).filter(Empresa.ativo.is_(True), filtro(Empresa))
                .order_by(Empresa.nome).limit(_LIMITE_BUSCA).all())
    return [
        *(DestinatarioBuscaOut(tipo="cliente", id=c.id, nome=c.nome, documento=c.cgc or c.cpf,
                               municipio=c.municipio, estado=c.estado) for c in clientes),
        *(DestinatarioBuscaOut(tipo="empresa", id=e.id, nome=e.nome, documento=e.cgc or e.cpf,
                               municipio=e.municipio, estado=e.estado, matriz_id=e.cliente,
                               matriz_nome=e.matriz_rel.nome if e.matriz_rel else None) for e in empresas),
    ]


_PROIBIDO_AGENTE = "Pelo Guardi o destinatário só é escolhido ({tipo, id}): o cadastro não é alterado por aqui"


def _assinatura(usuario: Usuario) -> str:
    """Nome para `vendedor`/`alterado_por`, com o bot quando veio pelo Guardi."""
    bot = via_agente(usuario)
    return f"{usuario.nome} via {bot}" if bot else usuario.nome


def _recusar_vinculo_da_tela(dados) -> None:
    # A forma {tipo, id} e' exclusiva do agente; a tela manda o bloco inteiro.
    if isinstance(dados.destinatario, DestinatarioVinculoIn):
        raise HTTPException(status_code=422, detail="destinatario incompleto: informe os dados do cadastro")


@router.get("/padrao")
def padrao(
    modelos: str = "",
    series: str = "",
    _: Usuario = Depends(get_current_usuario),
):
    """Padrao da proposta nova (fonte unica da tela e do Guardi). `modelos` e `series`
    entram como texto ja juntado ("Mark-X, Mercury"), como a tela fazia."""
    return proposta_padrao.montar_padrao(modelos, series)


@router.post("", response_model=PropostaOut, status_code=status.HTTP_201_CREATED)
def criar(
    dados: PropostaCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(_escrever),
):
    definir_contexto(db, usuario, "Proposta nova")
    if via_agente(usuario):
        dest = dados.destinatario
        if dest is not None and (not isinstance(dest, DestinatarioVinculoIn) or dest.tipo == "nova_empresa"):
            raise HTTPException(status_code=403, detail=_PROIBIDO_AGENTE)
        vinculo = copia = None
        with _erros_de_destinatario(db):
            if dest is not None:
                vinculo, copia = ps.vinculo_do_cadastro(db, dest.tipo, dest.id)
            proposta = ps.criar_proposta(db, dados.model_copy(update={"destinatario": None}),
                                         vendedor=usuario.nome, vinculo=vinculo, copia=copia)
        # Nada agenda o Tiny a partir do agente (spec da fase 2c); o card do TaskHS nao e' Tiny.
        if proposta.faturamento_mudou:
            _reespelhar_caixas_da_proposta(db, background_tasks, proposta)
        logger.info("proposta %s criada por %s", proposta.id, _assinatura(usuario))
        return ps.montar_saida(db, proposta)
    _recusar_vinculo_da_tela(dados)
    with _erros_de_destinatario(db):
        proposta = ps.criar_proposta(db, dados, vendedor=usuario.nome)
    saida = ps.montar_saida(db, proposta)
    _agendar_empresa_no_tiny(db, background_tasks, proposta)
    _agendar_cliente_no_tiny(db, background_tasks, proposta)
    _agendar_faturamento_no_tiny(db, background_tasks, proposta)
    if proposta.faturamento_mudou:
        _reespelhar_caixas_da_proposta(db, background_tasks, proposta)
    return saida


# ---------------------------------------------------------------------------
# Sub-rotas de {proposta_id} — precisam vir ANTES de GET/PUT/DELETE /{proposta_id}
# (senão o FastAPI casa "pdf"/"versoes"/"duplicar" como valor do path param).
# ---------------------------------------------------------------------------

@router.get("/{proposta_id}/pdf")
def pdf(
    proposta_id: int,
    download: int = 0,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_usuario),
):
    _proposta_ou_404(db, proposta_id, incluir_desabilitadas=True)
    try:
        conteudo = proposta_pdf.gerar_pdf(db, proposta_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Proposta não encontrada")
    return Response(
        content=conteudo,
        media_type="application/pdf",
        headers={"Content-Disposition": _content_disposition(download, f"proposta-{proposta_id}.pdf")},
    )


@router.get("/{proposta_id}/versoes", response_model=list[PropostaVersaoOut])
def versoes(
    proposta_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_usuario),
):
    _proposta_ou_404(db, proposta_id, incluir_desabilitadas=True)
    registros = (
        db.query(PropostaVersao)
        .filter(PropostaVersao.proposta == proposta_id)
        .order_by(PropostaVersao.numero_versao.desc())
        .all()
    )
    saida = []
    for v in registros:
        item = PropostaVersaoOut.model_validate(v)
        item.has_pdf = bool(v.pdf_path)
        saida.append(item)
    return saida


@router.get("/{proposta_id}/versoes/{versao_id}/pdf")
def versao_pdf(
    proposta_id: int,
    versao_id: int,
    download: int = 0,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_usuario),
):
    _proposta_ou_404(db, proposta_id, incluir_desabilitadas=True)
    v = (
        db.query(PropostaVersao)
        .filter(PropostaVersao.id == versao_id, PropostaVersao.proposta == proposta_id)
        .first()
    )
    if v is None:
        raise HTTPException(status_code=404, detail="Versão não encontrada")
    try:
        conteudo = proposta_pdf.ler_pdf_versao(v.pdf_path)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    nome = f"proposta-{proposta_id}-v{v.numero_versao}.pdf"
    return Response(
        content=conteudo,
        media_type="application/pdf",
        headers={"Content-Disposition": _content_disposition(download, nome)},
    )


@router.post("/{proposta_id}/duplicar", response_model=PropostaOut, status_code=status.HTTP_201_CREATED)
def duplicar(
    proposta_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(_escrever),
):
    """Clona a proposta original com número novo, mesmos itens/aparelhos/campos,
    `data` de hoje e `vendedor` = quem duplicou. Não copia versões — a nova
    proposta nasce sem histórico."""
    definir_contexto(db, usuario, "Proposta nova")
    original = _para_escrita(db, proposta_id)
    dados = PropostaCreate(
        contato=original.contato or (original.cliente_override or {}).get("contato"),
        vendedor=usuario.nome,
        data=date.today(),
        intro=original.intro,
        outros_itens=original.outros_itens,
        desconto=float(original.desconto or 0),
        frete=float(original.frete or 0),
        forma_envio=original.forma_envio,
        forma_frete=original.forma_frete,
        transportador=original.transportador,
        condicao_pagamento=original.condicao_pagamento,
        validade_dias=original.validade_dias,
        data_entrega=original.data_entrega,
        descricao_entrega=original.descricao_entrega,
        endereco_entrega_diferente=original.endereco_entrega_diferente,
        endereco_entrega=original.endereco_entrega,
        observacoes=original.observacoes,
        assinatura=original.assinatura,
        itens=[
            PropostaItemCreate(
                descricao=i.descricao, sku=i.sku, quantidade=float(i.quantidade),
                unidade=i.unidade, preco_un=float(i.preco_un),
            )
            for i in original.itens
        ],
        aparelhos=[
            PropostaAparelhoCreate(equipamento_cliente=a.equipamento_cliente)
            for a in original.aparelhos if a.equipamento_cliente is not None
        ],
    )
    with _erros_de_destinatario(db):
        nova = ps.criar_proposta(db, dados, vendedor=usuario.nome,
                                 vinculo=(original.cliente, original.empresa),
                                 copia=ps.destinatario_atual(original),
                                 faturamento_copiado=(original.faturar_cliente, original.faturar_empresa,
                                                      original.faturamento))
    saida = ps.montar_saida(db, nova)
    _agendar_cliente_no_tiny(db, background_tasks, nova)
    _agendar_faturamento_no_tiny(db, background_tasks, nova)
    return saida


@router.post("/{proposta_id}/faturar", response_model=PropostaOut)
def faturar(
    proposta_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(_faturar_gate),
):
    """Marca a proposta como faturada (Financeiro ou Admin). Idempotente:
    repetir numa proposta já faturada não altera `faturada_em`/`faturada_por`."""
    proposta = _para_escrita(db, proposta_id)
    if not proposta.faturada:
        proposta.faturada = True
        proposta.faturada_em = agora()
        proposta.faturada_por = usuario.nome
        db.commit()
        db.refresh(proposta)
    return ps.montar_saida(db, proposta)


@router.post("/{proposta_id}/desfaturar", response_model=PropostaOut)
def desfaturar(
    proposta_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(_desfaturar_gate),
):
    """Desfaz a marcação de faturada (só Admin). Idempotente: numa proposta
    já não-faturada é no-op."""
    proposta = _para_escrita(db, proposta_id)
    if proposta.faturada:
        proposta.faturada = False
        proposta.faturada_em = None
        proposta.faturada_por = None
        db.commit()
        db.refresh(proposta)
    return ps.montar_saida(db, proposta)


# ---------------------------------------------------------------------------
# CRUD por id
# ---------------------------------------------------------------------------

@router.get("/{proposta_id}", response_model=PropostaOut)
def obter(
    proposta_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_usuario),
):
    proposta = _proposta_ou_404(db, proposta_id, incluir_desabilitadas=True)
    return ps.montar_saida(db, proposta)


@router.put("/{proposta_id}", response_model=PropostaOut)
def atualizar(
    proposta_id: int,
    dados: PropostaUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(_escrever),
):
    definir_contexto(db, usuario, "Proposta nova")
    proposta = _para_escrita(db, proposta_id)
    if via_agente(usuario):
        if dados.destinatario is not None:
            raise HTTPException(status_code=403, detail=_PROIBIDO_AGENTE)
        if proposta.faturada:
            raise HTTPException(status_code=409, detail="proposta já faturada: altere pela tela do GestorHS")
        with _erros_de_destinatario(db):  # aparelho fora da frota continua 422
            atualizado = ps.atualizar_proposta(db, proposta, dados, alterado_por=_assinatura(usuario))
        if atualizado.faturamento_mudou:
            _reespelhar_caixas_da_proposta(db, background_tasks, atualizado)
        return ps.montar_saida(db, atualizado)  # sem Tiny a partir do agente
    _recusar_vinculo_da_tela(dados)
    if proposta.faturada and "faturamento" in dados.model_fields_set:
        gravado = ps._vinculo_faturamento(proposta)
        novo = (dados.faturamento.tipo, dados.faturamento.id) if dados.faturamento else None
        if novo != gravado:
            raise HTTPException(
                status_code=409,
                detail="proposta já faturada: desfaça o faturamento para trocar o CNPJ")
    with _erros_de_destinatario(db):
        atualizado = ps.atualizar_proposta(db, proposta, dados, alterado_por=usuario.nome)
    saida = ps.montar_saida(db, atualizado)
    _agendar_empresa_no_tiny(db, background_tasks, atualizado)
    _agendar_cliente_no_tiny(db, background_tasks, atualizado)
    _agendar_faturamento_no_tiny(db, background_tasks, atualizado)
    if atualizado.faturamento_mudou:
        _reespelhar_caixas_da_proposta(db, background_tasks, atualizado)
    return saida


@router.post("/{proposta_id}/desabilitar", response_model=PropostaOut)
def desabilitar(
    proposta_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(_escrever),
):
    """Tira a proposta de circulação sem apagar nada: some da lista, para de aceitar
    edição, e só um Administrador traz de volta (`/reativar`).

    Substituiu o antigo `DELETE`, que já fazia exatamente isto — mas com nome de
    exclusão definitiva, num documento ligado a caixa, OS e link público."""
    proposta = _proposta_ou_404(db, proposta_id, incluir_desabilitadas=True)
    if not proposta.is_deleted:
        proposta.is_deleted = True
        proposta.deleted_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(proposta)
    return ps.montar_saida(db, proposta)


@router.post("/{proposta_id}/reativar", response_model=PropostaOut)
def reativar(
    proposta_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(_reativar_gate),
):
    """Devolve a proposta à circulação. Só Administrador — mesma assimetria de
    faturar/desfaturar. Idempotente."""
    proposta = _proposta_ou_404(db, proposta_id, incluir_desabilitadas=True)
    if proposta.is_deleted:
        proposta.is_deleted = False
        proposta.deleted_at = None
        db.commit()
        db.refresh(proposta)
    return ps.montar_saida(db, proposta)
