# Separar OS em caixa nova — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Marcar N OS de uma caixa (fases 4/5/6) e separá-las numa única caixa nova, na mesma fase, com TaskHS e CRM atualizados.

**Architecture:** Núcleo puro de validação em `app/core/separar_caixa.py`; rota atômica `POST /caixas/{id}/separar` em `app/api/caixas.py` que cria a caixa, move, loga, commita e agenda as integrações (`agendar_espelhamento_caixa` nas duas, `agendar_card_caixa` na nova se já saiu do Laboratório). Frontend: checkbox por OS + botão + modal de confirmação em `CaixaDetailPage`.

**Tech Stack:** FastAPI · SQLAlchemy 2 · pytest (SQLite) · React 19 · Vitest.

**Spec:** `docs/superpowers/specs/2026-12-09-separar-caixa-design.md`

## Global Constraints
- Fases separáveis: `{4, 5, 6}` (lista explícita, nunca comparação por ID cru).
- Funções: Expedição e Administrador (`_escrita` no backend; `podeAbrirOS` no frontend).
- Resposta 201 com `CaixaDetalhe` da caixa **nova**.
- Mensagens em PT-BR; commits em PT-BR sem acentos, uma linha, **só quando o Erick pedir**.
- Remover `app/scripts/separar_os_caixa.py` e `tests/test_separar_os_caixa.py` (não commitados); reverter `payload_card_caixa` em `growthhs_cards.py` (`git checkout`) — a rota usa `agendar_card_caixa`.

## Review Focus
- OS cancelada (fase 9) marcada → 409 (não é ativa); canceladas não marcadas ficam na original.
- Marcar todas as ativas → 409 no backend e botão desabilitado no frontend.
- Ids repetidos na lista → 422 (senão a contagem de "sobra" engana).
- Caixa arquivada (`fase None`) → 409, não 500.
- GrowthHS: separar na fase 5 não cria card (nasce no avanço normal); na 6 cria só o da nova.

---

### Task 1: Núcleo puro + rota backend

**Files:**
- Create: `backend/app/core/separar_caixa.py`
- Modify: `backend/app/api/caixas.py` (rota após `vincular_ordem`), `backend/app/schemas/caixa_acoes.py` (`CaixaSepararIn`)
- Test: `backend/tests/test_caixa_separar.py`
- Delete: `backend/app/scripts/separar_os_caixa.py`, `backend/tests/test_separar_os_caixa.py`; revert `backend/app/api/growthhs_cards.py`

**Interfaces:**
- Produces: `FASES_SEPARAVEIS = (4, 5, 6)`; `motivo_recusa(fase_caixa: int | None, ativas_ids: list[int], pedidas: list[int]) -> tuple[int, str] | None` (devolve `(status_http, detail)` ou None); `CaixaSepararIn(ordens: list[int])` com `min_length=1`; `POST /caixas/{caixa_id}/separar` → 201 `CaixaDetalhe`.

- [ ] **Step 1: testes** em `test_caixa_separar.py` (fixtures `client_exp`, `fases_seed`, `db_session`; helper monta caixa fase 6, `data=2026-11-19`, 3 OS de 2 clientes, `desfecho_lab="concluido"`, mais 1 OS fase 9):
  - `test_separa_varias_os_numa_caixa_nova_mesma_fase`: POST com as 2 OS do cliente B → 201; `fase == 6`, `data == "2026-11-19"`, `obs == nome do cliente B`, `numero_proposta is None`, ids das ordens == as 2; original fica com a do A + a cancelada; `cliente_principal` de cada lado == seu cliente; OS movidas seguem fase 6 e `desfecho_lab == "concluido"`; `LogOS` com `"caixa nova #<id>"` nas movidas e `"separada"` na que fica.
  - `test_recusa_fase_fora_da_janela` parametrize `[10, 7, 8, None]` → 409.
  - `test_recusa_os_de_outra_caixa_ou_cancelada` → 409.
  - `test_recusa_separar_todas_as_ativas` → 409.
  - `test_recusa_lista_vazia_ou_repetida` → 422.
  - `test_funcao_sem_permissao` (`client` de outra função, ex. o do Laboratório existente em conftest) → 403.
  - `test_integracoes`: monkeypatch `app.api.caixas.agendar_espelhamento_caixa` e `app.api.caixas.agendar_card_caixa` registrando ids; fase 6 → espelhamento `{origem, nova}` e card `[nova]`; fase 5 → card nunca chamado.
  - Testes de `motivo_recusa` puro (um por recusa).
- [ ] **Step 2:** `cd backend && pytest -q tests/test_caixa_separar.py` → FAIL (import).
- [ ] **Step 3: implementar.** `motivo_recusa` checa nesta ordem: fase fora → 409 `"só caixa no Recebido, Laboratório ou Pós-Vendas pode ser separada"`; repetidos → 422; algum fora de `ativas_ids` → 409 `"OS #x não está ativa nesta caixa"`; `set(ativas) <= set(pedidas)` → 409 `"a caixa original precisa ficar com pelo menos uma OS"`. Rota: `_get_caixa`, `motivo_recusa` → `HTTPException`; `Caixa(data=cx.data, fase=cx.fase, obs=<cliente_nome da 1ª pedida> or cx.obs)`; move, `db.flush()`, `db.expire(cx, ["ordens"])`, `sincronizar_principal` nas duas, logs (`registrar_log` com o `usuario`), commit, refresh; agenda integrações; devolve a nova. Repetidos devolvidos pelo pydantic não — checar no núcleo (422 via HTTPException).
- [ ] **Step 4:** `pytest -q tests/test_caixa_separar.py` → PASS; `pytest -q -k "caixa or growthhs or taskhs"` → sem regressão.

### Task 2: Frontend — seleção, botão e modal

**Files:**
- Modify: `frontend/src/app/caixas/api.ts` (`separar`), `frontend/src/auth/roles.ts` (`podeSepararCaixa`), `frontend/src/app/caixas/CaixaDetailPage.tsx`
- Test: `frontend/src/app/caixas/CaixaDetailPage.test.tsx`, `frontend/src/auth/roles.test.ts` (se existir)

**Interfaces:**
- Consumes: `POST /caixas/{id}/separar` body `{ordens: number[]}` → `CaixaDetalhe`.
- Produces: `caixasApi.separar(id: number, ordens: number[]): Promise<CaixaDetalhe>`; `podeSepararCaixa(user: User | null, fase: number | null): boolean` = `podeAbrirOS(user) && fase ∈ {4,5,6}`.

- [ ] **Step 1: testes** (describe `'CaixaDetailPage — separar em caixa nova'`, mock `separar` no `vi.hoisted`):
  - checkbox `aria-label="Selecionar OS #<id>"` só nas OS ativas, só com caixa fase 6 e usuário Expedição;
  - sem marcar, botão `/separar em caixa nova/i` ausente; marcando 1 → `"Separar em caixa nova (1)"`;
  - marcando todas as ativas → botão desabilitado;
  - confirmar no modal → `separar(337, [ids])` e navega para `/app/caixas/<nova>`; modal mostra aviso do CRM (`/CRM/`) na fase 6;
  - caixa fase 10 → sem checkbox.
- [ ] **Step 2:** `cd frontend && npx vitest run src/app/caixas/CaixaDetailPage.test.tsx` → FAIL.
- [ ] **Step 3: implementar.** Estado `selecionadas: Set<number>`; coluna de checkbox antes de "OS"; botão ao lado de "Abrir OS"; modal (mesmo `Modal` do Mover) com lista "Fica" / "Vai para a caixa nova", aviso âmbar quando `caixa.fase === 6`: "Depois de separar, tire os aparelhos separados do card da caixa #<id> no CRM — o CRM não atualiza card que já existe."; erro da API no modal.
- [ ] **Step 4:** vitest → PASS; `npm run lint && npx tsc -b --noEmit && npm run build` → OK.

### Task 3: Changelog e CLAUDE.md
- [ ] `frontend/src/app/changelog/data.ts`: entrada `1.72.0`, `09/12/2026`, novidade: "Na tela da caixa, dá para marcar uma ou mais OS e separá-las numa caixa nova que já nasce na mesma fase (até o Pós-Vendas), sem refazer Expedição e Laboratório. TaskHS e CRM são atualizados; no CRM, tire à mão os aparelhos do card da caixa original."
- [ ] `CLAUDE.md`, seção do workflow, após o parágrafo "Reabrir caixa encerrada": um parágrafo sobre `POST /caixas/{id}/separar` (fases 4–6, mesma fase, caixa nova, integrações, card antigo do CRM manual).
- [ ] Verificação final: `pytest -q` (só as 4 falhas pré-existentes) e a checagem do frontend.
