import logging
import secrets
from typing import Callable

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models import Usuario, UsuarioCliente
from app.core.config import settings
from app.core.security import decodificar_token
from app.core.agente import TokenDeAgenteInvalido, agente_pode, eh_token_de_agente, validar_token_de_agente

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

logger = logging.getLogger(__name__)

_cred_invalida = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Credenciais inválidas",
    headers={"WWW-Authenticate": "Bearer"},
)


def _payload_valido(token: str, tipo_esperado: str) -> dict:
    try:
        dados = decodificar_token(token)
    except JWTError:
        raise _cred_invalida
    if dados.get("token_use") != "access" or dados.get("tipo") != tipo_esperado:
        raise _cred_invalida
    return dados


# Funcao somente leitura (nov/2026): vendedores e SDRs que so consultam a base.
# A trava e' AQUI, e nao rota a rota: toda escrita interna passa por este
# dependency (direto ou via require_funcao), entao rota nova ja nasce travada.
# test_funcao_consulta.py varre as rotas e garante isso. Espelha roles.ts.
FUNCAO_CONSULTA = "Consulta"
_METODOS_LEITURA = frozenset({"GET", "HEAD", "OPTIONS"})
# Escritas que sao do proprio usuario, nao da base.
_ESCRITA_LIBERADA_CONSULTA = frozenset({"/auth/trocar-senha"})


def _barrar_escrita_de_consulta(request: Request, usuario: Usuario) -> None:
    funcao = usuario.funcao_rel
    if funcao is None or funcao.descricao != FUNCAO_CONSULTA:
        return
    if request.method in _METODOS_LEITURA:
        return
    rota = request.scope.get("route")
    if getattr(rota, "path", None) in _ESCRITA_LIBERADA_CONSULTA:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Função Consulta é somente leitura")


def _usuario_do_agente(request: Request, token: str, db: Session) -> Usuario:
    """Token de agente do HS.OS (o Guardi consultando como o dono). Fase 1: so
    leitura, e so nas rotas de ROTAS_AGENTE (allowlist em core/agente.py)."""
    try:
        email, bot = validar_token_de_agente(token, settings.HSOS_AGENTE_CHAVE_PUBLICA)
    except TokenDeAgenteInvalido as exc:
        logger.warning("token de agente recusado: %s", exc)
        raise _cred_invalida
    # E-mail EXATO, sem normalizar: o sub e' o e-mail que o HS.OS tem do dono.
    usuario = db.query(Usuario).filter(Usuario.email == email).first()
    if usuario is None or not usuario.ativo:
        raise _cred_invalida
    rota = getattr(request.scope.get("route"), "path", None)
    if not agente_pode(request.method, rota):
        logger.warning("token de agente fora da allowlist: %s %s via %s", request.method, rota, bot)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Ação não permitida para o agente")
    # A trava da funcao Consulta vale tambem pelo Guardi (escrita do dono Consulta = 403).
    _barrar_escrita_de_consulta(request, usuario)
    request.state.agente = bot
    # Atributo transitorio no objeto do request: registrar_log e a trava do
    # sem_nota_fiscal leem daqui (nao ha request la dentro). O caminho normal zera.
    usuario.via_agente = bot
    logger.info("token de agente: %s via %s em %s %s", email, bot, request.method, rota)
    return usuario


def via_agente(usuario: Usuario | None) -> str | None:
    """O bot do HS.OS (act.sub) quando o usuario entrou por token de agente; senao None."""
    return getattr(usuario, "via_agente", None)


def eh_agente(request: Request) -> bool:
    """A requisicao veio com token de agente do HS.OS (so depois de get_current_usuario)."""
    return getattr(request.state, "agente", None) is not None


def get_current_usuario(request: Request, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Usuario:
    if eh_token_de_agente(token):
        return _usuario_do_agente(request, token, db)
    dados = _payload_valido(token, "usuario")
    try:
        sub_id = int(dados["sub"])
    except (KeyError, ValueError, TypeError):
        raise _cred_invalida
    usuario = db.query(Usuario).filter(Usuario.id == sub_id).first()
    if usuario is None or not usuario.ativo:
        raise _cred_invalida
    _barrar_escrita_de_consulta(request, usuario)
    usuario.via_agente = None
    return usuario


def get_current_cliente(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> UsuarioCliente:
    # O portal NUNCA aceita token de agente — recusa explicita, sem depender do
    # jose falhar no EdDSA.
    if eh_token_de_agente(token):
        raise _cred_invalida
    dados = _payload_valido(token, "cliente")
    try:
        sub_id = int(dados["sub"])
    except (KeyError, ValueError, TypeError):
        raise _cred_invalida
    cli = db.query(UsuarioCliente).filter(UsuarioCliente.id == sub_id).first()
    if cli is None:
        raise _cred_invalida
    if dados.get("cliente") != cli.cliente:
        raise _cred_invalida
    return cli


def _require_inbound_key(nome: str, chave: Callable[[], str]):
    """Factory da auth inbound por API key (GrowthHS e TaskHS): mesmo guard de
    seguranca, chaves independentes.

    `chave` e' um callable, nao o valor — precisa ser lido A CADA CHAMADA, nunca
    capturado no import, senao `monkeypatch.setattr(settings, ...)` dos testes
    para de funcionar (o closure ficaria preso ao valor de quando o modulo
    carregou).
    """
    def _checagem(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
        configurada = chave()
        if not configurada:
            raise HTTPException(status_code=503, detail=f"integracao inbound do {nome} desligada")
        try:
            # compare_digest lanca TypeError se algum dos lados tiver caractere
            # nao-ASCII (Starlette decodifica headers como latin-1) — trata como
            # chave invalida em vez de deixar vazar como 500.
            valido = bool(x_api_key) and secrets.compare_digest(x_api_key, configurada)
        except TypeError:
            valido = False
        if not valido:
            logger.warning("%s inbound: X-API-Key invalida ou ausente", nome)
            raise HTTPException(status_code=401, detail="api key invalida")
    return _checagem


require_growthhs_inbound = _require_inbound_key("GrowthHS", lambda: settings.GROWTHHS_INBOUND_API_KEY)
require_taskhs_inbound = _require_inbound_key("TaskHS", lambda: settings.TASKHS_INBOUND_API_KEY)


def require_funcao(*descricoes: str):
    def _checagem(usuario: Usuario = Depends(get_current_usuario), db: Session = Depends(get_db)) -> Usuario:
        from app.models import Funcao
        if usuario.funcao_id is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem função atribuída")
        funcao = db.query(Funcao).filter(Funcao.id == usuario.funcao_id).first()
        if funcao is None or funcao.descricao not in descricoes:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado para sua função")
        return usuario
    return _checagem


ADMIN = "Administrador"

# Quem pode CADASTRAR e TRANSFERIR clientes e aparelhos da frota.
# Fonte unica: usada pelos routers de clientes e de equipamentos_cliente.
# Expedicao entra porque da entrada de modulos novos no estoque (cadastro de aparelhos).
# ALTERAR e mais amplo — ver EDITOR_CADASTRO abaixo.
# EXCLUIR continua so com Administrador — e a unica acao destrutiva de verdade.
GESTOR_CADASTRO = (ADMIN, "Laboratório", "Expedição")

# Quem pode ALTERAR cadastro ja existente — os gestores acima MAIS o Comercial
# Pos-Vendas, que precisa corrigir endereco/dados do cliente e marcar aparelho
# como inativo. Derivada de GESTOR_CADASTRO de proposito: as duas nao podem
# divergir quando alguem mexer na primeira.
# CRIAR e TRANSFERIR seguem em GESTOR_CADASTRO; EXCLUIR segue so com ADMIN.
EDITOR_CADASTRO = GESTOR_CADASTRO + ("Comercial Pós-Vendas",)

# Quem pode cancelar UMA OS avulsa, em qualquer fase ativa. O motivo e' obrigatorio
# e o log grava quem cancelou, entao o rastro fica. Espelha podeCancelarOS no frontend.
CANCELA_OS = (ADMIN, "Laboratório", "Expedição")
# Expedicao cancela a CAIXA em qualquer fase ativa (dez/2026): e quem recebe e devolve
# a caixa, e o cliente desiste no meio do caminho. As demais funcoes seguem presas a
# funcao da fase. Espelho: podeCancelarCaixa em frontend/src/auth/roles.ts.
CANCELA_CAIXA_QUALQUER_FASE = ("Expedição",)
