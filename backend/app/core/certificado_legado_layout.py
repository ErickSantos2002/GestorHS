"""Remonta o certificado do sistema antigo no visual novo (puro, sem I/O de banco).

O HTML legado (`ordens.certificado`, CKEditor) tem sempre o mesmo esqueleto: cabecalho com
cliente/CNPJ/equipamento/modelo/serie/datas e secoes com titulo em negrito (PROCEDIMENTO,
PADRAO, RESULTADOS, NOTAS...). `extrair` le esse esqueleto em blocos — paragrafo (linhas) ou
tabela (linhas de celulas) — sem reescrever nenhuma frase; `montar` devolve o mesmo texto num
layout novo. Quem nao for lido (`None`) cai no formato antigo: nunca um certificado quebrado.

Nada e' inventado: campo ausente no original sai "—".
"""
from __future__ import annotations

import base64
import re
import unicodedata
from dataclasses import dataclass, field
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional, Union, cast

Bloco = tuple[str, Union[list[str], list[list[str]]]]   # ("p", linhas) | ("t", linhas de celulas)

_TITULOS = {
    "CONDICOES AMBIENTAIS": "Condições ambientais",
    "PROCEDIMENTO DE CALIBRACAO": "Procedimento de calibração",
    "PADRAO UTILIZADO": "Padrão utilizado",
    "RESULTADOS OBTIDOS": "Resultados obtidos",
    "NOTAS": "Notas",
}
_BLOCO_TAGS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li"}


@dataclass
class Secao:
    titulo: str
    blocos: list[Bloco] = field(default_factory=list)


@dataclass
class DadosLegado:
    cliente: str
    serie: str
    cnpj: str = ""
    cpf: str = ""
    equipamento: str = ""
    modelo: str = ""
    marca: str = ""
    data_verificacao: str = ""
    data_venda: str = ""
    data_emissao: str = ""
    secoes: list[Secao] = field(default_factory=list)
    signatario: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- leitura

def _limpa(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


def _chave(t: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return _limpa(sem_acento).upper().rstrip(":")


class _Blocos(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocos: list[Bloco] = []
        self._texto: list[str] = []
        self._tabela: Optional[list[list[str]]] = None
        self._celula: Optional[list[str]] = None

    def _fecha_paragrafo(self) -> None:
        if self._tabela is not None:
            return
        linhas = [_limpa(x) for x in "".join(self._texto).split("\n")]
        linhas = [x for x in linhas if x]
        if linhas:
            self.blocos.append(("p", linhas))
        self._texto = []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._fecha_paragrafo()
            self._tabela = []
        elif self._tabela is not None:
            if tag == "tr":
                self._tabela.append([])
            elif tag in ("td", "th"):
                if not self._tabela:
                    self._tabela.append([])
                self._celula = []
        elif tag == "br":
            self._texto.append("\n")
        elif tag in _BLOCO_TAGS:
            self._fecha_paragrafo()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if self._tabela is not None:
            if tag in ("td", "th") and self._celula is not None:
                self._tabela[-1].append(_limpa(" ".join(self._celula)))
                self._celula = None
            elif tag == "table":
                linhas = [r for r in self._tabela if any(r)]
                if linhas:
                    self.blocos.append(("t", linhas))
                self._tabela = None
        elif tag in _BLOCO_TAGS:
            self._fecha_paragrafo()

    def handle_data(self, data):
        if self._tabela is not None:
            if self._celula is not None:
                self._celula.append(data)
        else:
            self._texto.append(data)

    def close(self):
        super().close()
        self._fecha_paragrafo()


def _busca(padrao: str, texto: str) -> str:
    m = re.search(padrao, texto, re.IGNORECASE)
    return _limpa(m.group(1)) if m else ""


def extrair(html: str) -> Optional[DadosLegado]:
    if not html or not html.strip():
        return None
    p = _Blocos()
    p.feed(html)
    p.close()

    cabecalho: list[str] = []
    secoes: list[Secao] = []
    data_emissao = ""
    signatario: list[str] = []
    no_fim = False
    for tipo, conteudo in p.blocos:
        if tipo == "p":
            linhas = cast(list[str], conteudo)
            if len(linhas) == 1 and _chave(linhas[0]) in _TITULOS and not no_fim:
                secoes.append(Secao(_TITULOS[_chave(linhas[0])]))
                continue
            if linhas[0].lower().startswith("data da emiss"):
                data_emissao = _busca(r"certificado:?\s*(.+)$", linhas[0])
                no_fim = True
                signatario.extend(linhas[1:])
                continue
            if no_fim:
                signatario.extend(linhas)
                continue
            if _chave(linhas[0]).startswith("CERTIFICADO DE CALIBRA") and not secoes:
                continue
        if no_fim:
            continue
        if secoes:
            secoes[-1].blocos.append((tipo, conteudo))
        elif tipo == "p":
            cabecalho.extend(conteudo)  # type: ignore[arg-type]

    texto = " | ".join(cabecalho)
    dados = DadosLegado(
        cliente=_busca(r"Cliente:\s*([^|]+)", texto),
        serie=_busca(r"N\S*\s*de\s*S\S*rie:\s*([^|]+)", texto),
        cnpj=_busca(r"CNPJ:?\s*([\d./-]{11,})", texto),
        equipamento=_busca(r"Equipamento Calibrado:\s*([^|]+)", texto),
        modelo=_busca(r"Modelo:\s*(.*?)\s*(?:Marca:|N\S*\s*de\s*S\S*rie:|\|)", texto + " |"),
        marca=_busca(r"Marca:\s*(.*?)\s*(?:N\S*\s*de\s*S\S*rie:|\|)", texto + " |"),
        cpf=_busca(r"CPF:?\s*([\d.-]{11,})", texto),
        # o valor como esta no original, mesmo torto ("01/01/1"): nao se corrige certificado
        data_verificacao=_busca(r"Data da VERIFICA\S*:\s*(.*?)\s*(?:Data da Venda:|\|)", texto + " |"),
        data_venda=_busca(r"Data da Venda:\s*([^|]+)", texto),
        data_emissao=data_emissao,
        secoes=[s for s in secoes if s.blocos or s.titulo == "Resultados obtidos"],
        signatario=signatario,
    )
    tem_resultado = any(s.titulo == "Resultados obtidos" and s.blocos for s in dados.secoes)
    if not (dados.cliente and dados.serie and tem_resultado):
        return None
    return dados


# --------------------------------------------------------------------------- montagem
# Mesmo visual do certificado atual (modelos EPS-LAB do CKEditor: cabecalho em tabela, titulo
# azul, secoes "N - TITULO" com regua, duas paginas), mas SO com o que o antigo dizia: o texto
# fixo do modelo atual (tecnico, metodo, padrao, "APROVADO", garantia, selos ISO, revisao) NAO
# entra, porque afirmaria algo que o certificado antigo nao afirmou. Campo sem dado fica vazio.

_LOGO = Path(__file__).resolve().parent.parent / "assets" / "hs_logo_recortado.png"
_logo_cache: Optional[str] = None
_QUEBRA = '<div style="page-break-after: always;"></div>'
_S14 = '<span style="font-size:14px">'


def _logo_src() -> str:
    global _logo_cache
    if _logo_cache is None:
        try:
            _logo_cache = "data:image/png;base64," + base64.b64encode(_LOGO.read_bytes()).decode("ascii")
        except OSError:
            _logo_cache = ""
    return _logo_cache


def cabecalho_do_modelo(texto: Optional[str]) -> tuple[str, str]:
    """(codigo EPS-LAB, titulo) do modelo atual do aparelho; ("", "") se nao houver."""
    if not texto:
        return "", ""
    plano = _limpa(unescape(re.sub(r"<[^>]+>", " ", texto)))
    codigo = re.search(r"EPS-LAB-\d+", plano)
    titulo = re.search(r"T[ií]tulo\s*:\s*(.+?)\s*(?:P[áa]gina\s*:|$)", plano)
    return (codigo.group(0) if codigo else ""), (titulo.group(1) if titulo else "")


def _v(valor: str) -> str:
    return escape(valor) if valor else ""


def _cabecalho(codigo: str, titulo: str, pagina: int) -> str:
    logo = _logo_src()
    img = f'<img alt="Health &amp; Safety" height="54" src="{logo}" />' if logo else ""
    return (
        '<table border="1" cellpadding="0" cellspacing="0" style="width:100%"><tbody>'
        f'<tr><td rowspan="2" style="width:25%; text-align:center">{img}</td>'
        f'<td style="text-align:center"><strong>{_v(codigo)}</strong></td>'
        '<td style="text-align:center; width:25%"><strong>&nbsp;</strong></td></tr>'
        f'<tr><td style="text-align:center"><strong>Título : {_v(titulo)}</strong></td>'
        f'<td style="text-align:center; width:25%"><strong>Página : {pagina} de 2</strong></td></tr>'
        "</tbody></table>&nbsp;"
    )


def _secao(n: int, titulo: str, corpo: str) -> str:
    return f'<br /><span style="font-size:18px"><strong>{n} - {titulo}</strong></span><hr />{corpo}'


def _bloco_html(bloco: Bloco) -> str:
    tipo, conteudo = bloco
    if tipo == "p":
        return _S14 + "<br />".join(escape(x) for x in conteudo) + "</span><br />"  # type: ignore[union-attr]
    linhas: list[list[str]] = conteudo  # type: ignore[assignment]
    cab, *corpo = linhas
    td = '<td style="text-align:center">'
    html = ('<table align="center" border="1" cellpadding="1" cellspacing="0" style="width:90%"><tbody><tr>'
            + "".join(f"{td}<strong>{_v(c)}</strong></td>" for c in cab) + "</tr>")
    for r in corpo:
        r = r + [""] * (len(cab) - len(r))
        html += "<tr>" + "".join(f"{td}{_v(c)}</td>" for c in r) + "</tr>"
    return html + "</tbody></table><br />"


def _conteudo(d: DadosLegado, titulo: str) -> str:
    for s in d.secoes:
        if s.titulo == titulo:
            return "".join(_bloco_html(b) for b in s.blocos)
    return ""


def montar(d: DadosLegado, assinatura_src: str = "", *, codigo: str = "", titulo: str = "",
           ordem: Optional[int] = None) -> str:
    titulo = titulo or ("Certificado de Calibração " + d.modelo).strip()
    doc_dono = (f"CPF: {_v(d.cpf)}" if d.cpf and not d.cnpj else f"CNPJ: {_v(d.cnpj)}")
    td = "<td>"
    instrumento = (
        '<table style="border-collapse:collapse; width:100%"><tbody>'
        f"<tr>{td}Equipamento: {_v(d.equipamento)}</td>{td}Marca: {_v(d.marca)}</td>{td}Situação: </td></tr>"
        f"<tr>{td}N° Série: {_v(d.serie)}</td>{td}Modelo: {_v(d.modelo)}</td>{td}&nbsp;</td></tr>"
        f"<tr>{td}Data de calibração: {_v(d.data_verificacao)}</td>{td}Data de venda: {_v(d.data_venda)}</td></tr>"
        f'<tr><td colspan="2">Ordem Serviço: {ordem if ordem else ""}</td></tr>'
        "</tbody></table>"
    )
    ambientais = _conteudo(d, "Condições ambientais") or (
        '<table align="center" border="1" cellpadding="1" cellspacing="0" style="width:90%"><tbody><tr>'
        '<td style="text-align:center"><strong>Temperatura ºC</strong></td>'
        '<td style="text-align:center"><strong>Pressão Barométrica hPa</strong></td>'
        '<td style="text-align:center"><strong>Margem de temperatura padrão ºC</strong></td></tr>'
        '<tr><td style="text-align:center">&nbsp;</td><td style="text-align:center">&nbsp;</td>'
        '<td style="text-align:center">&nbsp;</td></tr></tbody></table>'
    )
    assinatura = f'<img alt="Assinatura" height="70" src="{escape(assinatura_src)}" /><br />' if assinatura_src else ""
    signatario = "<br />".join(escape(x) for x in d.signatario) or "Responsável Técnico"
    emissao = f"Data da emissão do certificado: {_v(d.data_emissao)}"

    pagina1 = (
        _cabecalho(codigo, titulo, 1)
        + '<div style="text-align: center;"><span style="color:#00b0f0"><span style="font-size:18px">'
          "<strong>CERTIFICAÇÃO DE CALIBRAÇÃO</strong></span><br /><span style=\"font-size:18px\">"
          "<strong>Certificado de Autorização de Oficina Nº </strong></span></span></div>"
        + _secao(1, "DADOS DO SOLICITANTE",
                 f"{_S14}Cliente: {_v(d.cliente)}</span><br />{_S14}{doc_dono}<br />Endereço: </span><br />")
        + _secao(2, "INSTRUMENTO CALIBRADO", instrumento)
        + _secao(3, "IDENTIFICAÇÃO DA CALIBRAÇÃO",
                 f"{_S14}Data de recebimento: <br />Local de calibração: <br />Endereço: </span><br />")
        + _secao(4, "CONDIÇÕES AMBIENTAIS", ambientais)
        + _secao(5, "RESUMO DO MÉTODO DE CALIBRAÇÃO", _conteudo(d, "Procedimento de calibração"))
        + _secao(6, "COMENTÁRIOS", _conteudo(d, "Notas"))
    )
    pagina2 = (
        _cabecalho(codigo, titulo, 2)
        + _secao(7, "EQUIPAMENTOS AUXILIARES", "")
        + _secao(8, "PADRÕES UTILIZADOS NA CALIBRAÇÃO", _conteudo(d, "Padrão utilizado"))
        + _secao(9, "RESULTADOS OBTIDOS", _conteudo(d, "Resultados obtidos"))
        + f'<br /><div style="text-align:center">{_S14}{emissao}</span><br /><br />'
          f'{assinatura}<span style="font-size:12px">{signatario}</span></div>'
    )
    return pagina1 + _QUEBRA + pagina2
