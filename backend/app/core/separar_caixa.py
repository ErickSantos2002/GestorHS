"""Separar OS de uma caixa numa caixa NOVA, na mesma fase — regra pura (sem I/O).

Existe porque aparelhos de clientes diferentes chegam juntos numa caixa, e cada
cliente precisa do proprio card no TaskHS e no CRM. Mover para uma caixa nova pela
tela faria a OS recomecar do Recebido (caixa nova nasce sem fase).

So ate o Pos-Vendas: do Financeiro em diante a caixa tem nota fiscal e pagamento,
que sao da CAIXA e nao se dividem. Lista explicita, nunca comparacao por ID cru
(o Financeiro e' o 10).
"""
from app.core import os_workflow as wf

FASES_SEPARAVEIS = (wf.FASE_RECEBIDO, wf.FASE_LABORATORIO, wf.FASE_POSVENDAS)


def motivo_recusa(fase_caixa: int | None, ativas_ids: list[int], pedidas: list[int], *,
                  so_modulo_fica: bool = False,
                  so_modulo_sai: bool = False) -> tuple[int, str] | None:
    """(status_http, detail) quando a separacao nao pode acontecer; None se pode.

    `so_modulo_fica`/`so_modulo_sai`: `fluxo_modulo.caixa_pula_posvendas` das OS que
    ficam e das que saem. No Pos-Vendas, caixa 100% Modulo nao tem saida
    (`PROXIMA_SO_MODULO` nao tem a 6, ela nunca devia estar la) — separar a deixaria
    travada sem botao. Nas fases 4 e 5 a rota e' recalculada no avanco, entao pode.
    """
    if fase_caixa not in FASES_SEPARAVEIS:
        return 409, "só caixa no Recebido, Laboratório ou Pós-Vendas pode ser separada"
    if not pedidas:
        return 422, "informe ao menos uma OS para separar"
    if len(set(pedidas)) != len(pedidas):
        return 422, "OS repetida na lista"
    ativas = set(ativas_ids)
    for oid in pedidas:
        if oid not in ativas:
            return 409, f"OS #{oid} não está ativa nesta caixa"
    if ativas <= set(pedidas):
        return 409, "a caixa original precisa ficar com pelo menos uma OS"
    if fase_caixa == wf.FASE_POSVENDAS and (so_modulo_fica or so_modulo_sai):
        return 409, ("no Pós-Vendas, separar deixaria uma caixa só de Módulo, que não "
                     "tem saída desta fase — separe os Módulos junto com o aparelho")
    return None


def principal_apos(candidato: int | None, clientes_ativos: list[int]) -> int | None:
    """Cliente principal de uma das caixas depois da separacao.

    Mantem o candidato (o principal da caixa original) se ele ainda tem OS ali; senao
    o cliente unico; com varios, None — o avanco do Recebido pede a escolha e as
    integracoes caem na 1a OS. Nunca deixa um principal que nao esta mais na caixa
    (o `sincronizar_principal` so grava quando ha cliente unico).
    """
    if candidato is not None and candidato in clientes_ativos:
        return candidato
    distintos = set(clientes_ativos)
    return next(iter(distintos)) if len(distintos) == 1 else None
