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
from html import escape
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

_LOGO = Path(__file__).resolve().parent.parent / "assets" / "hs_logo_recortado.png"
_logo_cache: Optional[str] = None


def _logo_src() -> str:
    global _logo_cache
    if _logo_cache is None:
        try:
            _logo_cache = "data:image/png;base64," + base64.b64encode(_LOGO.read_bytes()).decode("ascii")
        except OSError:
            _logo_cache = ""
    return _logo_cache


_CSS = """
@page { size: A4; }
* { box-sizing: border-box; }
body { margin: 0; color: #1d2939; font-family: "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
       font-size: 11.5px; line-height: 1.5; }
.hd { display: grid; grid-template-columns: 150px 1fr 150px; border: 1px solid #cfd6df; border-radius: 6px; }
.hd > div { padding: 10px; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }
.hd .meio { border-left: 1px solid #cfd6df; border-right: 1px solid #cfd6df; }
.hd img { max-height: 46px; max-width: 128px; }
.tt { font-size: 17px; font-weight: 700; color: #1565a8; letter-spacing: .03em; }
.sub { color: #667085; font-size: 10.5px; }
.sec { margin-top: 16px; break-inside: avoid; }
.sec h2 { margin: 0 0 7px; font-size: 12px; color: #1565a8; text-transform: uppercase; letter-spacing: .05em;
          border-bottom: 2px solid #2089cb; padding-bottom: 3px; }
.sec p { margin: 0 0 6px; }
.grade { display: grid; grid-template-columns: 1fr 1fr; gap: 3px 20px; }
.k { color: #667085; }
table { width: 100%; border-collapse: collapse; margin: 2px 0 6px; }
th { background: #eef5fb; font-weight: 600; text-align: center; padding: 6px; border: 1px solid #cfd6df; }
td { text-align: center; padding: 6px; border: 1px solid #cfd6df; }
.aprovado { display: inline-block; background: #e3f4ea; color: #067647; font-weight: 700; padding: 2px 12px; border-radius: 999px; }
.rodape { margin-top: 22px; display: flex; justify-content: space-between; align-items: flex-end;
          border-top: 1px solid #e4e9f0; padding-top: 10px; color: #667085; font-size: 10.5px; break-inside: avoid; }
.ass { text-align: center; color: #1d2939; min-width: 220px; }
.ass img { max-height: 70px; display: block; margin: 0 auto -6px; }
.ass .linha { border-top: 1px solid #98a2b3; margin: 28px auto 3px; }
.ass img + .linha { margin-top: 0; }
"""


def _txt(v: str) -> str:
    return escape(v) if v else "—"


def _bloco_html(bloco: Bloco) -> str:
    tipo, conteudo = bloco
    if tipo == "p":
        return "<p>" + "<br>".join(escape(x) for x in conteudo) + "</p>"  # type: ignore[union-attr]
    linhas: list[list[str]] = conteudo  # type: ignore[assignment]
    cab, *corpo = linhas

    def celula(v: str, tag: str) -> str:
        if tag == "td" and v.strip().lower() == "aprovado":
            return f'<td><span class="aprovado">{escape(v)}</span></td>'
        return f"<{tag}>{_txt(v)}</{tag}>"

    html = "<table><tr>" + "".join(celula(c, "th") for c in cab) + "</tr>"
    for r in corpo:
        r = r + [""] * (len(cab) - len(r))
        html += "<tr>" + "".join(celula(c, "td") for c in r) + "</tr>"
    return html + "</table>"


def montar(d: DadosLegado, assinatura_src: str = "") -> str:
    logo = _logo_src()
    emitido = f'<div class="sub">Emitido em {escape(d.data_emissao)}</div>' if d.data_emissao else ""
    secoes = [
        ("Dados do solicitante",
         f'<div class="grade"><div><span class="k">Cliente:</span> {_txt(d.cliente)}</div>'
         + (f'<div><span class="k">CPF:</span> {escape(d.cpf)}</div>' if d.cpf and not d.cnpj
            else f'<div><span class="k">CNPJ:</span> {_txt(d.cnpj)}</div>')
         + '</div>'),
        ("Instrumento calibrado",
         '<div class="grade">'
         f'<div><span class="k">Equipamento:</span> {_txt(d.equipamento)}</div>'
         f'<div><span class="k">Nº de série:</span> {_txt(d.serie)}</div>'
         f'<div><span class="k">Modelo:</span> {_txt(d.modelo)}</div>'
         f'<div><span class="k">Marca:</span> {_txt(d.marca)}</div>'
         f'<div><span class="k">Data da verificação:</span> {_txt(d.data_verificacao)}</div>'
         f'<div><span class="k">Data da venda:</span> {_txt(d.data_venda)}</div></div>'),
    ] + [(s.titulo, "".join(_bloco_html(b) for b in s.blocos) or "<p>—</p>") for s in d.secoes]

    corpo = "".join(
        f'<section class="sec"><h2>{i} · {escape(t)}</h2>{c}</section>'
        for i, (t, c) in enumerate(secoes, start=1)
    )
    assinatura = f'<img src="{escape(assinatura_src)}" alt="Assinatura">' if assinatura_src else ""
    nomes = "<br>".join(escape(x) for x in d.signatario) or "Responsável técnico"
    emissao = f"Data da emissão do certificado: {escape(d.data_emissao)}<br>" if d.data_emissao else ""

    return (
        '<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">'
        f"<title>Certificado de Calibração — {escape(d.serie)}</title><style>{_CSS}</style></head><body>"
        '<header class="hd">'
        f'<div>{f"<img src={chr(34)}{logo}{chr(34)} alt={chr(34)}Health &amp; Safety{chr(34)}>" if logo else "<b>Health &amp; Safety</b>"}</div>'
        f'<div class="meio"><div class="tt">CERTIFICADO DE CALIBRAÇÃO</div>{emitido}</div>'
        f'<div><div class="sub">Nº de série</div><b>{escape(d.serie)}</b></div>'
        "</header>"
        f"{corpo}"
        f'<footer class="rodape"><div>{emissao}Health &amp; Safety</div>'
        f'<div class="ass">{assinatura}<div class="linha"></div>{nomes}</div></footer>'
        "</body></html>"
    )
