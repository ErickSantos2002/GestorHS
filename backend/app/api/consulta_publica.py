"""Consulta publica de certificados (sem login): por CNPJ, por serie e certificados gerais."""
from collections import defaultdict
from dataclasses import asdict
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import (
    certificado_geral_link,
    certificado_legado_link,
    certificado_link,
    certificado_pdf_link,
    certificado_venda_link,
)
from app.core.calibracao import status_calibracao
from app.core.consulta_publica import (
    CertItem,
    DocumentoInvalido,
    normalizar_serie,
    ordenar,
    os_visivel,
    validar_cnpj,
)
from app.core.limite_ip import exigir_limite
from app.models import (
    CertificadoGeral,
    CertificadoVenda,
    Cliente,
    EquipamentoCliente,
    Manutencao,
    Ordem,
    OSCertificado,
)
from app.models.database import get_db
from app.schemas.consulta_publica import (
    AparelhoOut,
    CertGeralOut,
    CertItemOut,
    ConsultaCnpjOut,
    ConsultaSerieOut,
    ResumoOut,
)

router = APIRouter(prefix="/publico/consulta", tags=["consulta-publica"])

FUSO_SP = ZoneInfo("America/Sao_Paulo")
_TIPO_NOME = {"C": "calibracao", "M": "manutencao"}


def _dia(valor) -> date | None:
    if valor is None:
        return None
    if isinstance(valor, datetime):
        if valor.tzinfo is not None:
            valor = valor.astimezone(FUSO_SP)
        return valor.date()
    return valor


def _hoje() -> date:
    """Dia em Sao Paulo (o container roda em UTC); funcao propria para os testes fixarem."""
    return datetime.now(FUSO_SP).date()


def _dono_com_cnpj(aparelho: EquipamentoCliente) -> bool:
    cli = aparelho.cliente_rel
    if cli is None or not cli.cgc:
        return False
    try:
        validar_cnpj(cli.cgc)
    except DocumentoInvalido:
        return False
    return True


def _certificados_por_aparelho(db: Session, aparelhos: list[EquipamentoCliente]) -> dict[int, list[CertItem]]:
    """Uma consulta por fonte para a lista inteira de aparelhos (sem N+1)."""
    ids = [a.id for a in aparelhos]
    # LGPD: o PDF imprime nome/documento/endereco do dono, entao so ha download
    # quando o documento cadastrado e um CNPJ valido (CPF em `cgc` nao conta).
    sem_url = {a.id: not _dono_com_cnpj(a) for a in aparelhos}
    saida: dict[int, list[CertItem]] = defaultdict(list)
    if not ids:
        return saida

    def url(aparelho_id: int, valor: str | None) -> str | None:
        return None if sem_url[aparelho_id] else valor

    # 1) os_certificados (C/M)
    linhas = (
        db.query(OSCertificado.os, OSCertificado.tipo, OSCertificado.data_geracao,
                 Ordem.equipamento_cliente, Ordem.fase, Ordem.data_calibracao, Ordem.calib_cert)
        .join(Ordem, Ordem.id == OSCertificado.os)
        .filter(Ordem.equipamento_cliente.in_(ids))
        .all()
    )
    os_manut = [os_id for os_id, tipo, *_ in linhas if tipo == "M"]
    data_manut = dict(
        db.query(Manutencao.os, Manutencao.data_manutencao)
        .filter(Manutencao.os.in_(os_manut), Manutencao.data_manutencao.isnot(None)).all()
    ) if os_manut else {}
    os_com_c = set()
    for os_id, tipo, geracao, ec, fase, data_cal, calib_cert in linhas:
        if tipo == "C":
            os_com_c.add(os_id)
        if tipo not in _TIPO_NOME or not os_visivel(fase):
            continue
        saida[ec].append(CertItem(
            tipo=_TIPO_NOME[tipo],
            data=(data_manut.get(os_id) if tipo == "M" else None) or _dia(data_cal) or _dia(geracao),
            numero=calib_cert if tipo == "C" else None,
            url=url(ec, certificado_link.link_pdf(os_id, tipo)),
        ))

    # 2) PDF enviado por upload e 3) HTML legado (sem carregar o HTML)
    tem_legado = (Ordem.certificado.isnot(None)) & (func.length(func.trim(Ordem.certificado)) > 0)
    tem_pdf = (Ordem.pdf_certificado.isnot(None)) & (func.length(func.trim(Ordem.pdf_certificado)) > 0)
    ordens = (
        db.query(Ordem.id, Ordem.equipamento_cliente, Ordem.fase, Ordem.data_calibracao,
                 Ordem.calib_cert, tem_pdf, tem_legado)
        .filter(Ordem.equipamento_cliente.in_(ids), tem_pdf | tem_legado)
        .all()
    )
    for os_id, ec, fase, data_cal, calib_cert, pdf, legado in ordens:
        if not os_visivel(fase):
            continue
        if pdf and os_id not in os_com_c:
            saida[ec].append(CertItem("calibracao", _dia(data_cal), calib_cert,
                                      url(ec, certificado_pdf_link.link(os_id))))
        if legado and os_id not in os_com_c:
            saida[ec].append(CertItem("calibracao", _dia(data_cal), calib_cert,
                                      url(ec, certificado_legado_link.link(os_id))))

    # 4) certificados de venda
    for cv_id, ec, data_cal, calib_cert in (
        db.query(CertificadoVenda.id, CertificadoVenda.equipamento_cliente,
                 CertificadoVenda.data_calibracao, CertificadoVenda.calib_cert)
        .filter(CertificadoVenda.equipamento_cliente.in_(ids)).all()
    ):
        saida[ec].append(CertItem("venda", data_cal, calib_cert, url(ec, certificado_venda_link.link(cv_id))))

    return saida


def _montar(db: Session, aparelhos: list[EquipamentoCliente], com_patrimonio: bool) -> list[AparelhoOut]:
    certs = _certificados_por_aparelho(db, aparelhos)
    hoje = _hoje()
    return [
        AparelhoOut(
            id=a.id,
            descricao=a.equipamento_descricao,
            serie=a.serie,
            patrimonio=a.patrimonio if com_patrimonio else None,
            ult_calibragem=a.ult_calibragem,
            prox_calibragem=a.prox_calibragem,
            status=status_calibracao(a.prox_calibragem, hoje),
            certificados=[CertItemOut(**asdict(c)) for c in ordenar(certs.get(a.id, []))],
        )
        for a in aparelhos
    ]


def _validar(funcao, texto: str) -> str:
    try:
        return funcao(texto)
    except DocumentoInvalido as e:
        raise HTTPException(status_code=422, detail=e.mensagem)


@router.get("/cnpj/{cnpj:path}", response_model=ConsultaCnpjOut, dependencies=[Depends(exigir_limite)])
def consultar_cnpj(cnpj: str, db: Session = Depends(get_db)):
    digitos = _validar(validar_cnpj, cnpj)
    clientes = db.query(Cliente).filter(Cliente.cgc == digitos).order_by(Cliente.id).all()
    if not clientes:
        raise HTTPException(status_code=404, detail="nenhum cliente com este CNPJ")
    aparelhos = (
        db.query(EquipamentoCliente)
        .filter(EquipamentoCliente.cliente.in_([c.id for c in clientes]), EquipamentoCliente.ativo.is_(True))
        .order_by(EquipamentoCliente.id)
        .all()
    )
    itens = _montar(db, aparelhos, com_patrimonio=True)
    resumo = ResumoOut()
    for i in itens:
        setattr(resumo, i.status, getattr(resumo, i.status) + 1)
    return ConsultaCnpjOut(nome=clientes[0].nome, cnpj=digitos, resumo=resumo, aparelhos=itens)


@router.get("/serie/{serie:path}", response_model=ConsultaSerieOut, dependencies=[Depends(exigir_limite)])
def consultar_serie(serie: str, db: Session = Depends(get_db)):
    norm = _validar(normalizar_serie, serie)
    aparelhos = (
        db.query(EquipamentoCliente)
        .filter(func.upper(func.trim(EquipamentoCliente.serie)) == norm, EquipamentoCliente.ativo.is_(True))
        .order_by(EquipamentoCliente.id)
        .all()
    )
    if not aparelhos:
        raise HTTPException(status_code=404, detail="nenhum aparelho com esta série")
    return ConsultaSerieOut(aparelhos=_montar(db, aparelhos, com_patrimonio=False))


@router.get("/gerais", response_model=list[CertGeralOut])
def listar_gerais(db: Session = Depends(get_db)):
    return [
        CertGeralOut(id=c.id, nome=c.nome, data=_dia(c.data_upload), url=certificado_geral_link.link_certificado_geral(c.id))
        for c in db.query(CertificadoGeral).order_by(CertificadoGeral.data_upload.desc(), CertificadoGeral.id.desc()).all()
    ]
