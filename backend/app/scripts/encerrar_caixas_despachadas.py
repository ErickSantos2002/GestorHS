"""Encerramento das caixas que ja sairam da empresa mas ficaram abertas no GestorHS.

Em 26/11/2026 havia 145 caixas abertas no sistema (fases 4, 5, 6, 7 e 10) cujo card do
TaskHS ja estava em "Despachado (Correios)" (lista 210) — a expedicao despachou e o fluxo
do GestorHS ficou para tras, pulando etapas. Elas inflavam a contagem de caixas que estao
de fato na empresa. A conferencia foi feita contra o banco do TaskHS: o card automatico
(`external_source='gestorhs'`) ou, nas caixas antigas e nas de Phoebus+Modulo, o card
manual com "CX NNN" no titulo. Todas as 145 tinham card em 210.

CRITERIO (decidido pelo Erick em 26/11/2026):
  - caixa e OS ativas vao para a fase 8 (Finalizada), `situacao='F'` — INCLUSIVE as 26 OS
    (em 18 caixas) que sairam sem passar pelo laboratorio. Diferente do ENC-ADM de
    30/07/2026, que cancelou esse grupo.
  - `cod_retorno`, no lugar do rastreio dos Correios, recebe o MARCADOR, que diz que a OS
    foi finalizada pelo TI por nao ter passado pelo fluxo correto. E' tambem por ele que
    se acha (e reverte) o lote.
  - `data_retorno` = dia em que o card entrou em Despachado (ao meio-dia de SP, para o
    fuso nao trocar a data). O rastreio, quando o card tem, vai para o log da OS.
  - NAO marca `pago` nem `aceite` e NAO mexe em `desfecho_lab`: afirmaria pagamento, aval
    comercial e servico de laboratorio que ninguem registrou.
  - OS cancelada (fase 9) nao e' tocada. Caixa que ja nao esta ativa e' pulada, entao
    rodar de novo nao faz nada.
  - NAO mexe no TaskHS: os cards ja estao em Despachado, e o sync os arrastaria de volta.

SIMULA POR PADRAO. Para gravar: --aplicar

    python -m app.scripts.encerrar_caixas_despachadas
    python -m app.scripts.encerrar_caixas_despachadas --aplicar

Para achar tudo o que esta rodada fez:

    select * from ordens where cod_retorno = 'FINALIZADA PELO TI - FORA DO FLUXO 26/11/26';
"""
import argparse
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.api.ordens_acoes import registrar_log
from app.core import os_workflow as wf
from app.models import Caixa
from app.models.database import SessionLocal

DESTINO = wf.FASE_FINALIZADA     # 8

# Vai em `ordens.cod_retorno` (String(50)), no lugar do codigo dos Correios.
MARCADOR = "FINALIZADA PELO TI - FORA DO FLUXO 26/11/26"

# caixa -> (card do TaskHS em Despachado, dia em que entrou la, rastreio no card)
# Levantado do banco do TaskHS em 26/11/2026.
DESPACHADAS: dict[int, tuple[int, str, str]] = {
    396: (669, "2026-08-10", "AD770191297BR"),
    438: (404, "2026-08-18", "AD806072886BR"),
    511: (671, "2026-08-14", "AD793432552BR"),
    523: (421, "2026-08-26", ""),
    532: (399, "2026-09-01", "AD833730865BR"),
    551: (410, "2026-08-13", "AD789061223BR"),
    553: (408, "2026-10-05", "AD986964882BR"),
    570: (427, "2026-08-07", "AD763597685BR"),
    576: (426, "2026-09-30", "AD971720305BR"),
    587: (419, "2026-08-20", "AD816660665BR"),
    599: (396, "2026-09-02", "AD867373173BR"),
    601: (403, "2026-08-06", "AD759146605BR"),
    603: (411, "2026-11-06", "AE026442337BR"),
    606: (380, "2026-08-03", "AD743123686BR"),
    607: (398, "2026-08-12", "AD783920459BR"),
    618: (423, "2026-07-31", "AD738616856BR"),
    627: (402, "2026-08-06", "AD759372519BR"),
    644: (413, "2026-08-26", "AD837866719BR"),
    648: (417, "2026-08-21", "AD822109094BR"),
    649: (389, "2026-09-21", "AD938643786BR"),
    656: (416, "2026-08-03", "AD743001339BR"),
    661: (412, "2026-08-11", "AD778428269BR"),
    670: (379, "2026-09-22", "AD945126181BR"),
    672: (679, "2026-08-19", "AD811797653BR"),
    675: (684, "2026-08-05", "AD754857475BR"),
    676: (677, "2026-08-26", "AD837933081BR"),
    679: (2425, "2026-11-19", "AE177049855BR"),
    681: (682, "2026-08-05", "AD754820011BR"),
    686: (680, "2026-08-17", "AD798123218BR"),
    688: (683, "2026-08-05", "AD754874195BR"),
    694: (394, "2026-08-11", "AD777557409BR"),
    696: (407, "2026-08-19", "AD811068677BR"),
    698: (406, "2026-08-18", "AD806133191BR"),
    705: (658, "2026-08-18", ""),
    706: (667, "2026-08-03", "AD743058625BR"),
    707: (678, "2026-08-11", "AD777609083BR"),
    714: (385, "2026-08-20", "AD816688831BR"),
    720: (384, "2026-08-06", "AD759395599BR"),
    724: (666, "2026-09-30", "AD972773605BR"),
    727: (381, "2026-08-06", "AD759240606BR"),
    728: (662, "2026-08-12", "AD783820787BR"),
    729: (387, "2026-10-26", "AE063139377BR"),
    730: (382, "2026-09-18", "AD934413592BR"),
    736: (665, "2026-08-07", "AD763497081BR"),
    737: (664, "2026-08-04", "AD749627832BR"),
    738: (663, "2026-07-31", "AD738680015BR"),
    739: (378, "2026-08-13", "AD789543954BR"),
    754: (1617, "2026-08-28", "AD851542798BR"),
    845: (1613, "2026-08-18", "AD806023151BR"),
    846: (1614, "2026-08-18", "AD806023151BR"),
    847: (1615, "2026-07-31", "AD738554555BR"),
    851: (1629, "2026-08-21", "AD820819652BR"),
    858: (1638, "2026-09-11", "AD901831830BR"),
    866: (1650, "2026-07-31", "AD738644619BR"),
    867: (1651, "2026-07-31", "AD738701829BR"),
    868: (1652, "2026-07-31", "AD738525157BR"),
    869: (1653, "2026-07-31", "AD743962433BR"),
    879: (1693, "2026-08-11", "AD778338170BR"),
    882: (1696, "2026-08-20", "AD816631015BR"),
    910: (1745, "2026-09-30", "AD971593964BR"),
    920: (1762, "2026-10-02", "AD982267427BR"),
    933: (1797, "2026-08-19", "AD811879587BR"),
    942: (1814, "2026-11-16", "AD902477455BR"),
    945: (1817, "2026-10-09", "AE007725826BR"),
    958: (1849, "2026-10-01", "AD971626000BR"),
    960: (1851, "2026-09-30", "AD973007548BR"),
    961: (1854, "2026-10-16", "AE031645292BR"),
    965: (1858, "2026-09-28", "AD962301433BR"),
    974: (1874, "2026-09-30", "AD971561635BR"),
    975: (1876, "2026-10-05", "AD986352678BR"),
    976: (1878, "2026-10-01", "AD977513377BR"),
    983: (1888, "2026-10-26", "AE063681150BR"),
    985: (1897, "2026-10-22", "AE055417025BR"),
    1008: (1955, "2026-10-30", "AE084837334BR"),
    1011: (1964, "2026-09-28", "AD958905340BR"),
    1021: (1974, "2026-11-04", "AE100465228BR"),
    1025: (1979, "2026-10-30", "AE084626410BR"),
    1028: (1982, "2026-11-26", "AE204992633BR"),
    1030: (1984, "2026-10-13", "AE012900029BR"),
    1038: (2000, "2026-10-30", "AE084578440BR"),
    1041: (2010, "2026-10-26", "AE063159558BR"),
    1043: (2012, "2026-10-15", "AE026975469BR"),
    1049: (2018, "2026-10-21", "AE048515844BR"),
    1053: (2031, "2026-10-30", "AE084536762BR"),
    1056: (2039, "2026-10-29", "AE081128035BR"),
    1058: (2041, "2026-10-26", "AE063189550BR"),
    1061: (2044, "2026-10-01", "AD977553725BR"),
    1066: (2050, "2026-10-28", "AE076561955BR"),
    1070: (2054, "2026-11-13", "AE145986246BR"),
    1098: (2255, "2026-10-30", "AE084550375BR"),
    1103: (2265, "2026-11-23", "AE182208342BR"),
    1105: (2266, "2026-10-15", "AE027514914BR"),
    1107: (2276, "2026-10-30", "AE084502463BR"),
    1109: (2295, "2026-11-13", "AE145983749BR"),
    1111: (2299, "2026-11-23", "AE182209793BR"),
    1115: (2301, "2026-11-05", "AE107147065BR"),
    1117: (2303, "2026-11-23", "AE182212713BR"),
    1118: (2304, "2026-11-23", "AE182211911BR"),
    1121: (2307, "2026-11-25", "AE198941119BR"),
    1127: (2328, "2026-10-30", "AE085307430BR"),
    1133: (2349, "2026-11-10", "AE126441538BR"),
    1139: (2355, "2026-11-19", "AE177053458BR"),
    1140: (2356, "2026-10-26", "AE064087702BR"),
    1141: (2358, "2026-11-24", "AE192414953BR"),
    1142: (2359, "2026-11-05", "AE107142978BR"),
    1144: (2361, "2026-11-04", "AE100327235BR"),
    1151: (2371, "2026-10-30", "AE085330795BR"),
    1154: (2377, "2026-11-19", "AE176581025BR"),
    1162: (2392, "2026-11-06", "AE112934436BR"),
    1163: (2393, "2026-10-30", "AE085347782BR"),
    1166: (2397, "2026-11-12", "AE139916609BR"),
    1167: (2404, "2026-11-25", "AE198948721BR"),
    1168: (2405, "2026-11-26", "AE203754218BR"),
    1174: (2414, "2026-10-29", "AE081057127BR"),
    1178: (2419, "2026-11-26", "AE204993537BR"),
    1179: (2420, "2026-11-18", "AE171070753BR"),
    1185: (2429, "2026-11-19", "AE180392080BR"),
    1186: (2430, "2026-11-23", "AE182209056BR"),
    1192: (2449, "2026-11-24", "AE192411055BR"),
    1193: (2450, "2026-11-23", "AE182190598BR"),
    1197: (2464, "2026-11-24", "AE192409627BR"),
    1198: (2465, "2026-11-17", "AE159784853BR"),
    1203: (2470, "2026-11-18", "AE171076212BR"),
    1211: (2494, "2026-11-23", "AE182214127BR"),
    1213: (2496, "2026-11-26", "AE204996459BR"),
    1215: (2503, "2026-11-18", "AE171077133BR"),
    1219: (2507, "2026-11-17", "AE159786372BR"),
    1222: (2510, "2026-11-25", "AE198948721BR"),
    1230: (2520, "2026-11-17", "AE159781857BR"),
    1231: (2521, "2026-11-23", "AE182211050BR"),
    1232: (2522, "2026-11-17", "AE159781857BR"),
    1235: (2526, "2026-11-18", "AE171075217BR"),
    1237: (2529, "2026-11-24", "AE192412688BR"),
    1243: (2554, "2026-11-16", "AE151332424BR"),
    1248: (2566, "2026-11-18", "AE171078536BR"),
    1249: (2567, "2026-11-18", "AE171077133BR"),
    1251: (2569, "2026-11-26", "AE204994705BR"),
    1252: (2570, "2026-11-24", "AE192417328BR"),
    1253: (2571, "2026-11-19", "AE177054113BR"),
    1258: (2582, "2026-11-24", "AE192416279BR"),
    1259: (2583, "2026-11-19", "AE171074300BR"),
    1262: (2585, "2026-11-26", "AE204997732BR"),
    1269: (2599, "2026-11-24", "AE192413754BR"),
    1273: (2606, "2026-11-23", ""),
    1281: (2619, "2026-11-23", "AE182209056BR"),
}


def _data_retorno(dia: str) -> datetime:
    # 15h UTC = 12h em SP: a data nao muda em nenhum dos dois fusos.
    a, m, d = (int(p) for p in dia.split("-"))
    return datetime(a, m, d, 15, 0, tzinfo=timezone.utc)


def processar(db: Session, *, despachadas: dict[int, tuple[int, str, str]],
              aplicar: bool) -> dict:
    detalhes, puladas, ausentes = [], [], []
    total_ordens = 0

    for cx_id in sorted(despachadas):
        card, dia, rastreio = despachadas[cx_id]
        cx = db.get(Caixa, cx_id)
        if cx is None:
            ausentes.append(cx_id)
            continue
        if cx.fase is None or not wf.eh_ativa(cx.fase):
            puladas.append((cx_id, cx.fase))
            continue

        ativas = [o for o in cx.ordens if wf.eh_ativa(o.fase)]
        total_ordens += len(ativas)
        detalhes.append({
            "caixa": cx_id,
            "fase": cx.fase,
            "ordens": [o.id for o in ativas],
            "sem_lab": sum(1 for o in ativas if (o.desfecho_lab or "pendente") == "pendente"),
            "cliente": next((o.cliente_nome for o in ativas if o.cliente_nome), None),
            "card": card, "dia": dia, "rastreio": rastreio,
        })
        if not aplicar:
            continue

        quando = _data_retorno(dia)
        envio = f"card {card} do TaskHS em Despachado desde {dia}"
        if rastreio:
            envio += f", rastreio {rastreio}"
        for o in ativas:
            origem = o.fase
            o.fase = DESTINO
            o.situacao = "F"
            o.cod_retorno = MARCADOR
            o.data_retorno = quando
            registrar_log(db, o, None,
                          f"Caixa #{cx_id}: {origem} -> {DESTINO} (finalizada pelo TI: "
                          f"caixa ja despachada sem passar pelo fluxo correto; {envio})")
        cx.fase = DESTINO

    if aplicar:
        db.commit()

    return {"caixas": len(detalhes), "ordens": total_ordens, "detalhes": detalhes,
            "puladas": puladas, "ausentes": ausentes}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--aplicar", action="store_true",
                    help="grava de fato (sem isso, so simula)")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        r = processar(db, despachadas=DESPACHADAS, aplicar=args.aplicar)
    finally:
        db.close()

    for d in r["detalhes"]:
        sem_lab = f" · {d['sem_lab']} sem lab" if d["sem_lab"] else ""
        print(f"  caixa {d['caixa']} · fase {d['fase']} -> {DESTINO} · {d['cliente'] or '?'} · "
              f"{len(d['ordens'])} OS{sem_lab} · card {d['card']} em {d['dia']} "
              f"{d['rastreio'] or '(sem rastreio)'}")

    if r["puladas"]:
        print(f"\nPuladas, ja nao estavam ativas ({len(r['puladas'])}): "
              + ", ".join(f"{c} (fase {f})" for c, f in r["puladas"]))
    if r["ausentes"]:
        print(f"\nNAO ENCONTRADAS ({len(r['ausentes'])}): {r['ausentes']}")
    sem_lab = sum(d["sem_lab"] for d in r["detalhes"])
    print(f"\nCaixas: {r['caixas']} / OS: {r['ordens']} ({sem_lab} sem laboratorio) "
          f"· cod_retorno '{MARCADOR}'")
    if args.aplicar:
        print("APLICADO.")
    else:
        print("MODO SIMULACAO — NADA FOI GRAVADO. Rode com --aplicar para valer.")


if __name__ == "__main__":
    main()
