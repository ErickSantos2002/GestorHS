"""Endpoints públicos (sem autenticação). Hoje: download de certificado, nota fiscal e proposta por token."""
import threading
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.api.certificados import servir_certificado
from app.core import (
    certificado_geral_link,
    certificado_legado,
    certificado_legado_link,
    certificado_link,
    certificado_pdf_link,
    certificado_venda_link,
    nota_fiscal,
    nota_fiscal_link,
    proposta_link,
    proposta_pdf,
    storage,
)
from app.core.certificado_pdf import html_para_pdf
from app.core.certificado_legado_layout import cabecalho_do_modelo
from app.core.limite_ip import exigir_limite_download
from app.models import (CertificadoGeral, CertificadoModelo, CertificadoVenda, EquipamentoCliente, NotaFiscal,
                        OSCertificado, Ordem, Proposta)
from app.models.database import get_db

router = APIRouter(prefix="/publico", tags=["publico"])

# Cada render HTML->PDF sobe um Chromium: sem teto, a rota publica vira vetor de
# esgotamento de memoria. Poucos renders simultaneos; o excedente leva 503.
_RENDERS = threading.BoundedSemaphore(3)
_ESPERA_RENDER_S = 2.0
_CACHE_PDF = {"Cache-Control": "private, max-age=3600"}


@contextmanager
def _vaga_de_render():
    if not _RENDERS.acquire(timeout=_ESPERA_RENDER_S):
        raise HTTPException(
            status_code=503,
            detail="muitos pedidos de certificado ao mesmo tempo, tente novamente em instantes",
        )
    try:
        yield
    finally:
        _RENDERS.release()


def _renderizar(html: str) -> bytes:
    with _vaga_de_render():
        try:
            return html_para_pdf(html)
        except Exception:
            raise HTTPException(status_code=500, detail="falha ao gerar PDF")

SUBDIR_CERT_GERAL = "certificados-gerais"

def _disposicao(nome: str, baixar: bool) -> str:
    """`?baixar=1` manda o PDF como download (o site da consulta e' outro dominio, entao
    o atributo `download` do link seria ignorado pelo navegador); sem ele, abre na tela."""
    return f'{"attachment" if baixar else "inline"}; filename="{nome}"'


# nome público -> código do tipo no OSCertificado
_TIPO_POR_NOME = {v: k for k, v in certificado_link.NOME_PUBLICO.items()}  # calibracao->C, manutencao->M


@router.get("/certificado/{ordem_id}/{tipo}", dependencies=[Depends(exigir_limite_download)])
def baixar_certificado_publico(ordem_id: int, tipo: str, t: str = "", baixar: bool = False,
                               db: Session = Depends(get_db)):
    tipo_codigo = _TIPO_POR_NOME.get(tipo)
    if tipo_codigo is None:
        raise HTTPException(status_code=404, detail="tipo inválido")
    if not certificado_link.verificar(ordem_id, tipo_codigo, t):
        raise HTTPException(status_code=403, detail="link inválido")
    osc = db.query(OSCertificado).filter(
        OSCertificado.os == ordem_id, OSCertificado.tipo == tipo_codigo
    ).first()
    if osc is None or not osc.html:
        raise HTTPException(status_code=404, detail="certificado não encontrado")
    pdf = _renderizar(osc.html)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": _disposicao(f"certificado-{ordem_id}-{tipo}.pdf", baixar), **_CACHE_PDF},
    )


def _servir_nota_fiscal(ordem_id: int, basename: str | None):
    if not basename:
        raise HTTPException(status_code=404, detail="nota fiscal não encontrada")
    try:
        caminho = storage.caminho_arquivo(nota_fiscal.subdir(ordem_id), basename)
    except storage.ArquivoInvalido:
        raise HTTPException(status_code=404, detail="nota fiscal não encontrada")
    if not caminho.exists():
        raise HTTPException(status_code=404, detail="arquivo não encontrado")
    return FileResponse(
        caminho,
        media_type=nota_fiscal.media_type(basename),
        filename=nota_fiscal.nome_download(
            ordem_id, basename, nota_fiscal.ler_xml(caminho, basename)),
        headers={"X-Content-Type-Options": "nosniff"},
    )


def _servir_nota_da_caixa(db: Session, nota_id: int, tipo: str):
    nf = db.query(NotaFiscal).filter(NotaFiscal.id == nota_id).first()
    if nf is None:
        raise HTTPException(status_code=404, detail="nota fiscal não encontrada")
    basename = nf.arquivo_pdf if tipo == nota_fiscal_link.PDF else nf.arquivo_xml
    try:
        caminho = storage.caminho_arquivo(nota_fiscal.subdir_nota(nf.ordem, nf.caixa), basename)
    except storage.ArquivoInvalido:
        raise HTTPException(status_code=404, detail="nota fiscal não encontrada")
    if not caminho.exists():
        raise HTTPException(status_code=404, detail="arquivo não encontrado")
    return FileResponse(
        caminho,
        media_type=nota_fiscal.media_type(basename),
        filename=nota_fiscal.nome_download_nota(
            nf.numero, basename, nota_fiscal.ler_xml(caminho, basename)),
        headers={"X-Content-Type-Options": "nosniff"},
    )


# Rotas da nota da CAIXA declaradas ANTES das de OS por higiene: a rota mais
# especifica primeiro, para quem le achar o caminho literal antes do parametrico.
# NAO ha risco de colisao aqui — o Starlette casa por contagem de segmentos, e
# `/nota-fiscal/nota/{nota_id}` tem 3 contra os 2 de `/nota-fiscal/{ordem_id}`.
# (A ordem passaria a importar se algum dia existisse rota parametrica de MESMO
# numero de segmentos, ex.: `/nota-fiscal/{ordem_id}/{algo}`.)
@router.get("/nota-fiscal/nota/{nota_id}")
def baixar_nota_da_caixa_publica(nota_id: int, t: str = "", db: Session = Depends(get_db)):
    if not nota_fiscal_link.verificar_nota(nota_id, t):
        raise HTTPException(status_code=403, detail="link inválido")
    return _servir_nota_da_caixa(db, nota_id, nota_fiscal_link.PDF)


@router.get("/nota-fiscal/nota/{nota_id}/xml")
def baixar_nota_da_caixa_xml_publica(nota_id: int, t: str = "", db: Session = Depends(get_db)):
    """Token separado do PDF: sao dois arquivos distintos."""
    if not nota_fiscal_link.verificar_nota(nota_id, t, nota_fiscal_link.XML):
        raise HTTPException(status_code=403, detail="link inválido")
    return _servir_nota_da_caixa(db, nota_id, nota_fiscal_link.XML)


@router.get("/nota-fiscal/{ordem_id}")
def baixar_nota_fiscal_publica(ordem_id: int, t: str = "", db: Session = Depends(get_db)):
    if not nota_fiscal_link.verificar(ordem_id, t):
        raise HTTPException(status_code=403, detail="link inválido")
    o = db.query(Ordem).filter(Ordem.id == ordem_id).first()
    return _servir_nota_fiscal(ordem_id, o.nota_fiscal if o else None)


@router.get("/nota-fiscal/{ordem_id}/xml")
def baixar_nota_fiscal_xml_publica(ordem_id: int, t: str = "", db: Session = Depends(get_db)):
    """Rota separada, e token separado do PDF: sao dois arquivos distintos."""
    if not nota_fiscal_link.verificar(ordem_id, t, nota_fiscal_link.XML):
        raise HTTPException(status_code=403, detail="link inválido")
    o = db.query(Ordem).filter(Ordem.id == ordem_id).first()
    return _servir_nota_fiscal(ordem_id, o.nota_fiscal_xml if o else None)


@router.get("/proposta/{proposta_id}")
def baixar_proposta_publica(proposta_id: int, t: str = "", db: Session = Depends(get_db)):
    if not proposta_link.verificar(proposta_id, t):
        raise HTTPException(status_code=403, detail="link inválido")
    # Desabilitar tira a proposta de circulação aqui também: o link vive no card do
    # TaskHS e continuaria servindo o PDF de uma proposta que a equipe tirou do ar.
    desabilitada = (
        db.query(Proposta.id)
        .filter(Proposta.id == proposta_id, Proposta.is_deleted.is_(True))
        .first()
    )
    if desabilitada is not None:
        raise HTTPException(status_code=404, detail="proposta não encontrada")
    try:
        conteudo = proposta_pdf.gerar_pdf(db, proposta_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="proposta não encontrada")
    return Response(
        content=conteudo,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="proposta-{proposta_id}.pdf"'},
    )


@router.get("/certificado-geral/{cert_id}", dependencies=[Depends(exigir_limite_download)])
def baixar_certificado_geral_publico(cert_id: int, t: str = "", baixar: bool = False,
                                     db: Session = Depends(get_db)):
    if not certificado_geral_link.verificar(cert_id, t):
        raise HTTPException(status_code=403, detail="link inválido")
    c = db.query(CertificadoGeral).filter(CertificadoGeral.id == cert_id).first()
    if c is None or not c.arquivo:
        raise HTTPException(status_code=404, detail="certificado não encontrado")
    try:
        caminho = storage.caminho_arquivo(SUBDIR_CERT_GERAL, c.arquivo)
    except storage.ArquivoInvalido:
        raise HTTPException(status_code=404, detail="arquivo não encontrado")
    if not caminho.exists():
        raise HTTPException(status_code=404, detail="arquivo não encontrado")
    return FileResponse(
        caminho,
        media_type="application/pdf",
        headers={
            "Content-Disposition": _disposicao(f"certificado-geral-{cert_id}.pdf", baixar),
            **_CACHE_PDF,
            "X-Content-Type-Options": "nosniff",
        },
    )


def _pdf_inline(html: str, nome: str, baixar: bool = False) -> Response:
    pdf = _renderizar(html)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": _disposicao(nome, baixar), **_CACHE_PDF},
    )


@router.get("/certificado-venda/{cv_id}", dependencies=[Depends(exigir_limite_download)])
def baixar_certificado_venda_publico(cv_id: int, t: str = "", baixar: bool = False,
                                     db: Session = Depends(get_db)):
    if not certificado_venda_link.verificar(cv_id, t):
        raise HTTPException(status_code=403, detail="link inválido")
    cv = db.query(CertificadoVenda).filter(CertificadoVenda.id == cv_id).first()
    if cv is None or not cv.html:
        raise HTTPException(status_code=404, detail="certificado não encontrado")
    return _pdf_inline(cv.html, f"certificado-venda-{cv_id}.pdf", baixar=baixar)


@router.get("/certificado-pdf/{ordem_id}", dependencies=[Depends(exigir_limite_download)])
def baixar_certificado_pdf_publico(ordem_id: int, t: str = "", baixar: bool = False,
                                   db: Session = Depends(get_db)):
    if not certificado_pdf_link.verificar(ordem_id, t):
        raise HTTPException(status_code=403, detail="link inválido")
    o = db.query(Ordem).filter(Ordem.id == ordem_id).first()
    if o is None:
        raise HTTPException(status_code=404, detail="certificado não encontrado")
    resp = servir_certificado(o)
    if not isinstance(resp, RedirectResponse):  # so corpo de PDF leva cache
        resp.headers.update(_CACHE_PDF)
        if baixar:
            resp.headers["Content-Disposition"] = _disposicao(f"certificado-{ordem_id}.pdf", True)
    return resp


@router.get("/certificado-legado/{ordem_id}", dependencies=[Depends(exigir_limite_download)])
def baixar_certificado_legado_publico(ordem_id: int, t: str = "", baixar: bool = False,
                                      db: Session = Depends(get_db)):
    if not certificado_legado_link.verificar(ordem_id, t):
        raise HTTPException(status_code=403, detail="link inválido")
    o = db.query(Ordem).filter(Ordem.id == ordem_id).first()
    if o is None or not o.certificado:
        raise HTTPException(status_code=404, detail="certificado não encontrado")
    codigo, titulo = cabecalho_do_modelo(_texto_do_modelo(db, o))
    html = certificado_legado.renderizar(o.certificado, codigo=codigo, titulo=titulo, ordem=o.id)
    return _pdf_inline(html, f"certificado-legado-{ordem_id}.pdf", baixar=baixar)


def _texto_do_modelo(db: Session, o: Ordem) -> str | None:
    """Texto do modelo de certificado de calibracao atual do aparelho da OS (para o
    cabecalho EPS-LAB do legado). Sem aparelho ou sem modelo: None."""
    if not o.equipamento_cliente:
        return None
    ec = db.get(EquipamentoCliente, o.equipamento_cliente)
    if ec is None or not ec.equipamento:
        return None
    m = (db.query(CertificadoModelo)
         .filter(CertificadoModelo.equipamento == ec.equipamento, CertificadoModelo.tipo == "C").first())
    return m.texto if m else None
