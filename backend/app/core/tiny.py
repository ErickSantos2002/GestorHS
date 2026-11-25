"""Regras puras da integracao com o Tiny ERP (API v2). Sem I/O.

O que a API do Tiny faz de diferente, verificado na conta da empresa em
16/09/2026 (ver a spec):

- HTTP e' sempre 200; o que vale e' `retorno.status` / `retorno.codigo_erro`.
- "nao encontrado" e' o ERRO 20, nao uma lista vazia.
- Sem `tipos_contato`, o contato nasce como "Outro" — os contatos da empresa
  sao "Cliente". E o campo ACUMULA a cada alteracao.
- `contato.alterar.php` APAGA o que nao for enviado: por isso a edicao le o
  contato antes e devolve inteiro o que e' do Tiny (codigo, tipos, fantasia,
  pessoas de contato, e-mail de NFe...).
- O Tiny casa o municipio pela tabela dele: aceitou "Araucaria" sem acento e
  preencheu a UF sozinho. Nao normalizamos nada aqui.
"""
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Optional

NAO_ENCONTRADO = 20
DUPLICIDADE = 30
VALIDACAO = 31
TOKEN_INVALIDO = 2
LIMITE = (6, 11)

# Limite de caracteres do Tiny para o nome do contato.
_MAX_NOME = 50


@dataclass
class Resultado:
    """Leitura do `retorno` do Tiny, seja de pesquisa, inclusao ou alteracao."""
    ok: bool
    id: Optional[int] = None
    codigo_erro: Optional[int] = None
    mensagem: str = ""
    # Falha que passa sozinha sem vir do Tiny (rede, timeout). Separada do
    # codigo_erro para o script nao dizer "o Tiny bloqueou" quando caiu a internet.
    tentar_de_novo: bool = False
    # CNPJ/CPF do contato achado, como o Tiny devolveu (com ou sem mascara).
    # Sem ele nao da para saber se o contato e' mesmo o desta empresa.
    documento: Optional[str] = None

    @property
    def nao_encontrado(self) -> bool:
        return self.codigo_erro == NAO_ENCONTRADO

    @property
    def duplicidade(self) -> bool:
        return self.codigo_erro == DUPLICIDADE

    @property
    def deve_tentar_de_novo(self) -> bool:
        """Bloqueio por excesso de chamadas ou falha de rede: passa sozinho,
        nao e' erro de dado."""
        return self.tentar_de_novo or self.codigo_erro in LIMITE


def _texto(v) -> str:
    return str(v or "").strip()


def montar_contato(empresa) -> dict:
    """Campos que o GestorHS e' dono. Campo vazio fica de fora do payload."""
    cgc, cpf = _texto(empresa.cgc), _texto(empresa.cpf)
    contato = {
        "nome": _texto(empresa.nome)[:_MAX_NOME],
        "cpf_cnpj": cgc or cpf,
        "tipo_pessoa": "J" if cgc else "F",
        "ie": _texto(empresa.insc_est),
        "endereco": _texto(empresa.endereco),
        "numero": _texto(empresa.numero),
        "complemento": _texto(empresa.complemento),
        "bairro": _texto(empresa.bairro),
        "cidade": _texto(empresa.municipio),
        "uf": _texto(empresa.estado),
        "cep": _texto(empresa.cep),
        "email": _texto(empresa.email),
        "fone": _texto(empresa.telefone),
    }
    return {k: v for k, v in contato.items() if v != ""}


def contato_para_criar(empresa) -> dict:
    """`tipos_contato` SO aqui: na alteracao ele acumularia."""
    return {
        "sequencia": 1,
        "situacao": "A",
        **montar_contato(empresa),
        "tipos_contato": [{"tipo": "Cliente"}],
    }


# Valores que o `contato.alterar.php` aceita em `situacao`. O `obter` devolve
# tambem "B" (bloqueado), que o alterar recusa: reenviar o valor do Tiny travava
# a edicao para sempre (Innovasul, 25/11/2026), e trocar por "A"/"I" desfaria la
# um bloqueio que alguem pos de proposito.
SITUACOES_ALTERAVEIS = frozenset({"A", "I", "E"})


def motivo_para_nao_alterar(atual: dict) -> str | None:
    """Mensagem para a tela quando o contato do Tiny nao pode ser alterado daqui."""
    situacao = _texto(atual.get("situacao"))
    if not situacao or situacao in SITUACOES_ALTERAVEIS:
        return None
    if situacao == "B":
        return "contato bloqueado no Tiny: desbloqueie la e reenvie"
    return f"situacao do contato no Tiny nao permite alterar ({situacao}): ajuste la e reenvie"


def contato_para_alterar(empresa, atual: dict) -> dict:
    """Contato INTEIRO: o que veio do Tiny por baixo, os nossos campos por cima."""
    contato = dict(atual)
    contato.update(montar_contato(empresa))
    contato["sequencia"] = 1
    # A situacao e' do Tiny, nao daqui: forcar "A" reativava la o contato que
    # alguem tinha inativado. So a CRIACAO nasce ativa.
    contato["situacao"] = atual.get("situacao") or "A"
    return contato


def _complemento_do_cliente(valor) -> str:
    """O legado preenchia complemento vazio com "-": so traco/espaco e' vazio."""
    texto = _texto(valor)
    return "" if not texto.strip("- ") else texto


def _cliente_como_empresa(cliente) -> SimpleNamespace:
    """Traduz o Cliente para os nomes que `montar_contato` le.

    Diferencas do legado: `numero` e' BigInteger, o telefone mora em
    `telefones` (plural) e o complemento vazio veio como "-".
    """
    return SimpleNamespace(
        nome=cliente.nome, cgc=cliente.cgc, cpf=cliente.cpf, insc_est=cliente.insc_est,
        endereco=cliente.endereco,
        numero=None if cliente.numero is None else str(cliente.numero),
        complemento=_complemento_do_cliente(cliente.complemento),
        bairro=cliente.bairro, municipio=cliente.municipio, estado=cliente.estado,
        cep=cliente.cep, email=cliente.email, telefone=cliente.telefones,
    )


def contato_cliente_para_criar(cliente) -> dict:
    """Payload de inclusao para o Cliente destinatario de proposta.

    So existe a CRIACAO: contato de Cliente que ja existe no Tiny e' adotado e
    nunca alterado — o cadastro do legado tende a ser pior que o de la.
    """
    return contato_para_criar(_cliente_como_empresa(cliente))


def _mensagem(erros) -> str:
    if isinstance(erros, list):
        return "; ".join(_texto(e.get("erro") if isinstance(e, dict) else e) for e in erros).strip("; ")
    return _texto(erros)


def _do_contato(contato: dict) -> Resultado:
    """Um contato da pesquisa (`contatos`) ou do obter (`contato`)."""
    try:
        tiny_id = int(contato.get("id"))
    except (TypeError, ValueError):
        return Resultado(ok=False, mensagem="contato sem id")
    return Resultado(ok=True, id=tiny_id, documento=_texto(contato.get("cpf_cnpj")) or None)


def so_digitos(documento) -> str:
    """O Tiny devolve o documento com mascara; o GestorHS guarda so os digitos."""
    return "".join(c for c in _texto(documento) if c.isdigit())


def escolher_contato(corpo: dict, documento: str) -> Resultado:
    """Adota o contato da pesquisa SO quando o documento bate.

    A pesquisa por `cpf_cnpj` do Tiny devolve por aproximacao: com varios
    cadastros na mesma raiz de CNPJ (a base tem 7 na raiz 05571228), pegar
    `contatos[0]` gruda a empresa no contato de outra filial — e dali em diante
    toda edicao daqui sobrescreve o cadastro da vizinha.
    """
    retorno = (corpo or {}).get("retorno")
    achados = retorno.get("contatos") or [] if isinstance(retorno, dict) else []
    alvo = so_digitos(documento)
    for item in achados:
        resultado = _do_contato((item or {}).get("contato", {}))
        if resultado.ok and alvo and so_digitos(resultado.documento) == alvo:
            return resultado
    if achados:
        return Resultado(ok=False, mensagem="contato encontrado com documento diferente")
    return ler_resposta(corpo)


def _codigo(valor) -> Optional[int]:
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def ler_resposta(corpo: dict) -> Resultado:
    retorno = (corpo or {}).get("retorno")
    if not isinstance(retorno, dict):
        return Resultado(ok=False, mensagem="resposta do Tiny fora do formato esperado")

    registros = retorno.get("registros") or []
    registro = (registros[0] or {}).get("registro", {}) if registros else {}

    if _texto(retorno.get("status")) != "OK":
        # Na inclusao/alteracao o Tiny poe o erro DENTRO do registro (codigo 31 de
        # validacao, 30 de duplicidade) e o nivel de cima vem so com "Erro". Ler so
        # o de cima gravava "erro sem descricao" e escondia a duplicidade (23/09/2026).
        codigo = _codigo(retorno.get("codigo_erro"))
        if codigo is None:
            codigo = _codigo(registro.get("codigo_erro"))
        mensagem = _mensagem(retorno.get("erros")) or _mensagem(registro.get("erros"))
        return Resultado(ok=False, codigo_erro=codigo, mensagem=mensagem or "erro sem descricao")

    if registros:
        if _texto(registro.get("status")) != "OK":
            return Resultado(ok=False, codigo_erro=_codigo(registro.get("codigo_erro")),
                             mensagem=_mensagem(registro.get("erros")) or "registro recusado")
        try:
            return Resultado(ok=True, id=int(registro.get("id")))
        except (TypeError, ValueError):
            return Resultado(ok=False, mensagem="registro sem id")

    contatos = retorno.get("contatos") or []
    if contatos:
        return _do_contato(contatos[0].get("contato", {}))

    contato = retorno.get("contato")
    if isinstance(contato, dict):
        return _do_contato(contato)

    return Resultado(ok=False, mensagem="resposta OK sem registros nem contatos")
