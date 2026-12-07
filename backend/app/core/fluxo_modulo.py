"""Modulo e Phoebus tem regras proprias — duas, que NAO coincidem.

Desde dez/2026 o par do EBS segue as MESMAS regras: o EBS-010 (37) vale como o
Phoebus (`hospedeiros()`) e o Modulo para EBS (49) como o Modulo PHOEBUS
(`modulos()`). Abaixo, "Phoebus" quer dizer "Phoebus ou EBS" e "Modulo" quer
dizer "qualquer um dos dois modulos".

1. Caixa que contenha um deles nao vira card no board do GrowthHS
   (`caixa_de_modulo`, `any`). Board comercial: Phoebus nao tem proposta la,
   entao qualquer OS de modulo/phoebus na caixa basta para bloquear. Consumido
   por `api/growthhs_cards.py` e pelo ramo GrowthHS de `api/logs_integracao.py`.
2. Caixa 100% Modulo nao passa pelo Pos-Vendas E fica fora do board do TaskHS
   (`caixa_so_de_modulo`, `all`; `caixa_pula_posvendas` delega a ele).
   Consumido por `api/caixas.py`, `api/espelhamento.py`, pelo ramo TaskHS de
   `api/logs_integracao.py` e pelos scripts.

Desde o inbound do TaskHS (18/09/2026) caixa com Phoebus PASSA a virar card no
TaskHS — e' o elo de que o avanco 6->10 depende — mesmo continuando bloqueada
no board do GrowthHS. `api/espelhamento.py` (o board do TaskHS) NAO consome
mais `caixa_de_modulo`; ate essa data consumia, e a pergunta 2 reaproveitava o
predicado da 1, o que fazia caixa de Phoebus+Modulo pular o comercial sem
dever. Logica pura, sem I/O.

Fora do escopo de proposito: as cargas por CLIENTE do GrowthHS (atrasados,
vencendo) continuam mandando modulo, porque o modulo e' o item que de fato
calibra e o elo com o Phoebus foi construido para aparecer nesses payloads.
"""

from app.core.config import settings


def hospedeiros() -> set[int]:
    """Aparelhos que recebem modulo: Phoebus (36) e EBS-010 (37)."""
    return {settings.EQUIPAMENTO_PHOEBUS_ID, settings.EQUIPAMENTO_EBS_ID}


def modulos() -> set[int]:
    """Modulos de calibracao: o do PHOEBUS (47) e o para EBS (49)."""
    return {settings.EQUIPAMENTO_MODULO_ID, settings.EQUIPAMENTO_MODULO_EBS_ID}


def equipamentos_de_modulo() -> set[int]:
    """Ids de catalogo que bloqueiam o card do GrowthHS: hospedeiros + modulos.

    Lido a cada chamada em vez de num set de modulo: uma constante de modulo
    congelaria o valor no momento do import, furando override por env e
    monkeypatch em teste.
    """
    return hospedeiros() | modulos()


def os_de_modulo(ordem) -> bool:
    """True se o equipamento da OS e' modulo ou phoebus.

    `getattr` com default protege os fakes (SimpleNamespace) que os testes
    das integracoes montam sem a property; OS real sempre tem. OS sem
    equipamento vinculado devolve None, que nao esta no conjunto -> False.
    """
    return getattr(ordem, "equipamento_catalogo", None) in equipamentos_de_modulo()


def rotulo_modulo(ordens) -> str | None:
    """Que tipo de serviço de módulo a caixa carrega: `phoebus`, `modulo`, `ambos` ou None.

    Alimenta o aviso do Financeiro no quadro de Ordens — a caixa chega lá sem ter
    passado pelo Pos-Vendas, e quem recebe precisa saber por que. Os tres estados sao
    reais na base: no Financeiro de 18/09/2026 havia 7 caixas com os dois juntos (o
    aparelho e o modulo dele viajam na mesma caixa) e 1 so com modulo.

    Aparelho comum na mesma caixa nao muda o rotulo: o aviso e' sobre o que ha de
    Phoebus/modulo ali. O rotulo fala de COMPOSICAO, nao de desvio de fase — desde
    18/09/2026 so a caixa 100% Modulo desvia, e `rotulo_modulo` continua marcando
    Phoebus e o par. A implicacao que vale (e tem teste) e' a estreita: caixa que
    desvia tem rotulo 'modulo'.
    """
    hosp, mods = hospedeiros(), modulos()
    tem_phoebus = any(getattr(o, "equipamento_catalogo", None) in hosp for o in ordens)
    tem_modulo = any(getattr(o, "equipamento_catalogo", None) in mods for o in ordens)
    if tem_phoebus and tem_modulo:
        return "ambos"
    if tem_phoebus:
        return "phoebus"
    if tem_modulo:
        return "modulo"
    return None


def caixa_de_modulo(ordens) -> bool:
    """True se QUALQUER OS da lista e' de modulo/phoebus — bloqueia o CARD do
    GrowthHS.

    Responde SO a pergunta do board comercial; caixa mista bloqueia. NAO vale
    mais para o board do TaskHS (`api/espelhamento.py` usa `caixa_so_de_modulo`
    desde 18/09/2026) nem para o desvio do Pos-Vendas, que e'
    `caixa_pula_posvendas`, mais estreito.

    Recebe a lista de ordens JA FILTRADA pelo chamador (nao a caixa), para que o
    critério de "quais OS contam" fique visivel no ponto de uso.
    """
    return any(os_de_modulo(o) for o in ordens)


def caixa_so_de_modulo(ordens) -> bool:
    """True SO se todas as OS sao Modulo (47 ou 49). Nucleo de DUAS decisoes: pular o
    Pos-Vendas e ficar fora do board do TaskHS.

    ⚠️ "modulo" aqui e' ESTRITAMENTE `modulos()` (47 e 49). Em `caixa_de_modulo`, logo
    acima, "modulo" quer dizer "modulo OU phoebus" (`any`) — nomes parecidos,
    conjuntos diferentes. `caixa_de_modulo` segue valendo para o board do
    GrowthHS, que e' comercial e onde Phoebus nao tem proposta.

    Recebe a lista de ordens JA FILTRADA pelo chamador. Lista vazia devolve
    False: caixa sem OS ativa nao tem para onde desviar nem card a suprimir.
    """
    ativas = list(ordens)
    mods = modulos()
    return bool(ativas) and all(
        getattr(o, "equipamento_catalogo", None) in mods for o in ativas)


def caixa_pula_posvendas(ordens) -> bool:
    """A caixa 100% Modulo e' a unica que nao passa pelo comercial.

    Delega a `caixa_so_de_modulo`: o criterio e' o mesmo, e o nome existe porque
    "pula o Pos-Vendas" e' a frase que descreve a decisao no `api/caixas.py`.
    Foi reaproveitar o predicado ERRADO para esta pergunta que mandou 7 caixas de
    Phoebus+Modulo ao Financeiro sem aceite em 18/09/2026.
    """
    return caixa_so_de_modulo(ordens)
