from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models import Usuario, Cliente, EquipamentoCliente
from app.api.deps import get_current_usuario, require_funcao, GESTOR_CADASTRO, EDITOR_CADASTRO
from app.api.cadastros_common import excluir_protegido
from app.api.exportar_common import carregar_ate_o_teto, nome_do_modelo, resposta_xlsx
from app.models.historico_eventos import definir_contexto
from app.core.busca import digitos_de_documento
from app.core.config import settings
from app.core.empresa_servico import DocumentoDuplicado, checar_documento_livre
from app.core.exportacoes import COLUNAS_CLIENTES, linha_cliente
from app.models.cadastro_historico import CadastroHistorico
from app.schemas.cadastro_historico import HistoricoOut
from app.schemas.clientes import ClienteListOut, ClientesPage, ClienteOut, ClienteCreate, ClienteUpdate

router = APIRouter(prefix="/clientes", tags=["clientes"])
ADMIN = "Administrador"


def _conferir_contra_empresas(db: Session, cgc, cpf, cliente_id=None) -> None:
    """Documento e' unico somando clientes e empresas. Daqui so se olha Empresa:
    duplicata antiga entre clientes nao pode travar o cadastro."""
    try:
        checar_documento_livre(db, cgc, cpf, cliente_id=cliente_id, incluir_clientes=False)
    except DocumentoDuplicado as e:
        raise HTTPException(status_code=409, detail=str(e))


# Busca por serie so a partir daqui: com 1 ou 2 caracteres ela casaria com
# centenas de aparelhos e a lista viraria quase o cadastro inteiro. Nome,
# municipio e documento nao tem minimo.
_MINIMO_SERIE = 3


def _query_clientes(db: Session, q: str | None = None, equipamento: int | None = None):
    """Filtros da lista de clientes. Usado por listar() e por exportar() —
    ter um lugar so' impede que a planilha ignore um filtro novo em silencio."""
    query = db.query(Cliente)
    if equipamento is not None:
        # "Quem tem este modelo HOJE": so aparelho ativo, e o estoque da HS (que
        # e' cadastrado como cliente) fica de fora — seria falso positivo para
        # quem prospecta. EXISTS para o cliente com N aparelhos aparecer uma vez.
        query = query.filter(
            Cliente.id != settings.CLIENTE_ESTOQUE_HS_ID,
            db.query(EquipamentoCliente.id)
            .filter(
                EquipamentoCliente.cliente == Cliente.id,
                EquipamentoCliente.equipamento == equipamento,
                EquipamentoCliente.ativo.is_(True),
            )
            .exists(),
        )
    if q:
        termo = f"%{q}%"
        filtros = [Cliente.nome.ilike(termo), Cliente.municipio.ilike(termo)]
        if len(q.strip()) >= _MINIMO_SERIE:
            # Dono do aparelho: "de quem e' esta serie?" resolvido na mesma busca.
            # EXISTS, e nao join, para o cliente com dois aparelhos que casam nao
            # aparecer duas vezes na lista (nem contar duas vezes no total).
            filtros.append(
                db.query(EquipamentoCliente.id)
                .filter(
                    EquipamentoCliente.cliente == Cliente.id,
                    EquipamentoCliente.serie.ilike(termo),
                )
                .exists()
            )
        digitos = digitos_de_documento(q)
        if digitos:
            termo_doc = f"%{digitos}%"
            filtros += [Cliente.cgc.ilike(termo_doc), Cliente.cpf.ilike(termo_doc)]
        query = query.filter(or_(*filtros))
    return query.order_by(Cliente.nome)


@router.get("", response_model=ClientesPage)
def listar(
    q: str | None = None,
    equipamento: int | None = None,
    offset: int = 0,
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_usuario),
):
    query = _query_clientes(db, q=q, equipamento=equipamento)
    total = query.count()
    items = query.offset(offset).limit(limit).all()
    return ClientesPage(items=[ClienteListOut.model_validate(c) for c in items], total=total)


@router.get("/exportar", response_class=Response)
def exportar(
    q: str | None = None,
    equipamento: int | None = None,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_usuario),
):
    itens = carregar_ate_o_teto(_query_clientes(db, q=q, equipamento=equipamento))
    return resposta_xlsx(
        "clientes", "Clientes", COLUNAS_CLIENTES,
        [linha_cliente(c) for c in itens],
        {"Busca": q, "Modelo": nome_do_modelo(db, equipamento)},
    )


@router.get("/{cliente_id}", response_model=ClienteOut)
def obter(cliente_id: int, db: Session = Depends(get_db), _: Usuario = Depends(get_current_usuario)):
    obj = db.query(Cliente).filter(Cliente.id == cliente_id).first()
    if obj is None:
        raise HTTPException(status_code=404, detail="não encontrado")
    return obj


@router.get("/{cliente_id}/historico", response_model=list[HistoricoOut])
def historico(cliente_id: int, db: Session = Depends(get_db), _: Usuario = Depends(get_current_usuario)):
    if db.query(Cliente.id).filter(Cliente.id == cliente_id).first() is None:
        raise HTTPException(status_code=404, detail="não encontrado")
    return (db.query(CadastroHistorico)
            .filter(CadastroHistorico.tipo == "cliente", CadastroHistorico.cadastro_id == cliente_id)
            .order_by(CadastroHistorico.quando.desc(), CadastroHistorico.id.desc()).all())


@router.post("", response_model=ClienteOut, status_code=status.HTTP_201_CREATED)
def criar(dados: ClienteCreate, db: Session = Depends(get_db), usuario: Usuario = Depends(require_funcao(*GESTOR_CADASTRO))):
    definir_contexto(db, usuario, "Tela de Clientes")
    _conferir_contra_empresas(db, dados.cgc, dados.cpf)
    obj = Cliente(**dados.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/{cliente_id}", response_model=ClienteOut)
def atualizar(cliente_id: int, dados: ClienteUpdate, db: Session = Depends(get_db), usuario: Usuario = Depends(require_funcao(*EDITOR_CADASTRO))):
    definir_contexto(db, usuario, "Tela de Clientes")
    obj = db.query(Cliente).filter(Cliente.id == cliente_id).first()
    if obj is None:
        raise HTTPException(status_code=404, detail="não encontrado")
    mudancas = dados.model_dump(exclude_unset=True)
    if "cgc" in mudancas or "cpf" in mudancas:
        _conferir_contra_empresas(db, mudancas.get("cgc"), mudancas.get("cpf"), cliente_id=obj.id)
    for chave, valor in mudancas.items():
        setattr(obj, chave, valor)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/{cliente_id}", status_code=status.HTTP_204_NO_CONTENT)
def excluir(cliente_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(require_funcao(ADMIN))):
    definir_contexto(db, usuario, "Tela de Clientes")
    obj = db.query(Cliente).filter(Cliente.id == cliente_id).first()
    if obj is None:
        raise HTTPException(status_code=404, detail="não encontrado")
    excluir_protegido(db, obj)
