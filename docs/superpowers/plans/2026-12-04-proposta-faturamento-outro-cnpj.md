# Proposta faturada em outro CNPJ — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A proposta pode apontar um cadastro (Cliente ou Empresa) de faturamento diferente do destinatário. O CNPJ de faturamento fica visível no PDF, na tela da caixa, na confirmação de "Marcar como Faturada" e na obs4 do card do TaskHS.

**Architecture:** Duas FKs (`faturar_cliente`, `faturar_empresa`) e uma cópia congelada `faturamento` (JSON, escrita só pelo servidor) em `propostas`, reaproveitando `vinculo_do_cadastro`. O núcleo fica em `proposta_servico.py`; as rotas só ligam agente/tela/Tiny/TaskHS. Nenhuma trava existente muda de regra.

**Tech Stack:** FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 · pytest (SQLite in-memory) · React 19 + TS · Vitest/Testing Library.

**Spec:** `docs/superpowers/specs/2026-12-04-proposta-faturamento-outro-cnpj-design.md`

## Global Constraints

- Código, nomes, rotas e mensagens em PT-BR. Commits em Conventional Commits, PT-BR **sem acentos**, uma linha, **sem trailer de co-autor**.
- Branch `feat/faturamento-outro-cnpj`. Há outros agentes no repo: conferir a branch antes de cada git e **nunca `git add -A`** (adicionar arquivo por arquivo).
- Migração `0035_proposta_faturamento.py`, aditiva. Vai para produção **antes** do deploy.
- `faturamento` só é escrita pelo servidor. No máximo uma de `faturar_cliente`/`faturar_empresa` preenchida.
- Proposta **sem** faturamento: PDF, obs4 e respostas saem idênticos aos de hoje.
- Regras de "Marcar como Faturada", `conferir()`/`clientes_da_caixa()` e inbound do GrowthHS **não mudam**.
- Fase nunca comparada por ID cru: usar as constantes de `app/core/os_workflow.py`.
- Verificação do frontend antes de commitar: `npm run lint && npx tsc -b --noEmit && npm run build`.
- Baseline: 4 testes do backend falham sempre nesta máquina (memória `gestorhs-falhas-teste-preexistentes`). Rodar `pytest -q` antes de começar e comparar com essa lista.

## Review Focus

1. **PUT que reenvia o mesmo vínculo com o cadastro desativado** tem de salvar normalmente e manter a cópia. Uma proposta antiga não pode virar impossível de editar. → teste na Task 2.
2. **Cadastro de faturamento apagado/unificado** (FK `SET NULL`, cópia mantida): o modal não pode mandar `faturamento: null` sem o usuário pedir, senão apagaria o aviso em silêncio. → teste na Task 6.
3. **Duplicar proposta com faturamento** leva FK e cópia sem recongelar. → teste na Task 2.
4. **Obs4 pela corrente inteira** (HTTP → `agendar_espelhamento_caixa` → `_montar_payload_caixa`): `faturamento=` esquecido na chamada passaria nos testes unitários. → teste na Task 5.
5. **Mudar faturamento com a caixa na fase 7/8** não pode reespelhar o card, porque o arrastaria de volta na lista. → teste na Task 5.

---

### Task 1: Esquema — migração, model, schemas e `unificar_clientes`

**Files:**
- Create: `backend/alembic/versions/0035_proposta_faturamento.py`
- Modify: `backend/app/models/proposta.py`, `backend/app/schemas/proposta.py`, `backend/app/scripts/unificar_clientes.py` (`REFERENCIAS`)
- Test: `backend/tests/test_unificar_clientes.py`

**Interfaces:**
- Produces: colunas `Proposta.faturar_cliente: int|None`, `Proposta.faturar_empresa: int|None`, `Proposta.faturamento: dict|None`.
- Produces: `class FaturamentoVinculoIn(BaseModel)`: `tipo: Literal["cliente","empresa"]`, `id: int`, `model_config = ConfigDict(extra="forbid")`.
- Produces: `PropostaCreate.faturamento: Optional[FaturamentoVinculoIn] = None`, `PropostaUpdate.faturamento: Optional[FaturamentoVinculoIn] = None` (o PUT distingue ausente de `null` por `model_fields_set`).
- Produces: `PropostaOut.faturamento: Optional[dict]`, `faturar_cliente: Optional[int]`, `faturar_empresa: Optional[int]`.

- [ ] **Step 1: Criar a branch** `git switch -c feat/faturamento-outro-cnpj` a partir da `main`, e commitar a spec e o plano: `git add docs/superpowers/specs/2026-12-04-proposta-faturamento-outro-cnpj-design.md docs/superpowers/plans/2026-12-04-proposta-faturamento-outro-cnpj.md` → `docs(spec): proposta faturada em outro CNPJ` e `docs(plan): proposta faturada em outro CNPJ` (dois commits).
- [ ] **Step 2: Teste que falha** em `test_unificar_clientes.py`: `test_reaponta_faturar_cliente_da_proposta`. Proposta com `faturar_cliente = absorvido.id`. Depois de unificar com `--aplicar`, `faturar_cliente == sobrevivente.id`. Seguir o padrão dos testes vizinhos que reapontam `propostas.cliente`.
- [ ] **Step 3: Rodar** `pytest tests/test_unificar_clientes.py -q`. Esperado: FAIL (coluna inexistente).
- [ ] **Step 4: Implementar.**
  - Migração `0035` com `down_revision` = a revisão da `0034`: três `add_column`; FKs `ON DELETE SET NULL` para `clientes.id`/`empresas.id`; índices nas duas FKs; `downgrade` reverso.
  - Model: as colunas logo após `destinatario`, com um comentário "cópia congelada; só o servidor escreve".
  - Schemas: as interfaces acima.
  - `REFERENCIAS`: acrescentar `("propostas", "faturar_cliente")`.
- [ ] **Step 5: Rodar** `pytest tests/test_unificar_clientes.py tests/test_propostas.py -q`. Esperado: PASS.
- [ ] **Step 6: Commit** `feat(propostas): colunas de faturamento em outro CNPJ (migracao 0035)`.

### Task 2: Núcleo — aplicar, congelar, duplicar e snapshot

**Files:**
- Modify: `backend/app/core/proposta_servico.py`, `backend/app/api/propostas.py` (`criar`, `atualizar`, `duplicar`, mapeamento de erro)
- Test: `backend/tests/test_propostas_faturamento.py` (novo)

**Interfaces:**
- Consumes: Task 1.
- Produces: `class FaturamentoInvalido(DestinatarioInvalido)` (cai no 422 de `_erros_de_destinatario`). Cadastro inativo reaproveita `DestinatarioInativo` (409).
- Produces: `def aplicar_faturamento(db: Session, proposta: Proposta, fat: Optional[FaturamentoVinculoIn]) -> bool`. Devolve `True` se o vínculo mudou (incluindo remoção).
- Produces: `def copia_faturamento(db: Session, tipo: str, cadastro_id: int) -> dict`. É `vinculo_do_cadastro(...)[1]` com `inscricao_estadual = registro.insc_est` (texto ou `None`). **Não** mexer em `dados_destinatario`.
- Produces: atributo transitório `proposta.faturamento_mudou: bool`, lido pelas Tasks 3 e 5.

Regras de `aplicar_faturamento` (spec, seção Payload):
- `fat is None` → zera as duas FKs e a cópia.
- `(fat.tipo, fat.id)` igual ao destinatário (`cliente` sem `empresa`, ou `empresa`) → `FaturamentoInvalido("faturamento igual ao destinatário")`.
- Mesmo `{tipo, id}` já gravado e cadastro **inativo** → mantém a cópia, devolve `False`. Ativo → recongela.
- Vínculo novo ou trocado → `vinculo_do_cadastro` (422 inexistente / 409 inativo) e grava FK e cópia.
- A comparação com o destinatário roda **depois** de `_aplicar_destinatario`, para valer contra o destinatário final.

Fios:
- `criar_proposta`: chama quando `dados.faturamento` não é nulo.
- `atualizar_proposta`: chama só se `"faturamento" in dados.model_fields_set`.
- `duplicar`: copia `faturar_cliente`, `faturar_empresa` e `faturamento` da original, sem recongelar.
- Agente: no `criar` e no `atualizar` aceita `faturamento` (já é só vínculo); o agente continua sem agendar Tiny.
- `snapshot_proposta` ganha `faturamento_nome` e `faturamento_documento`. `montar_saida` já expõe pelos campos do model.

- [ ] **Step 1: Testes que falham** (em `test_propostas_faturamento.py`, com `client_comercial`/`db_session` como em `test_propostas_tiny_cliente.py`):
  - `test_criar_com_faturamento_congela_copia`: `r.json()["faturamento"]["documento"] == CNPJ_B`, `["inscricao_estadual"] == "123"`, `faturar_cliente == b.id`.
  - `test_criar_com_faturamento_empresa`: `faturar_empresa == e.id` e `faturar_cliente is None`.
  - `test_put_sem_campo_nao_mexe` / `test_put_null_remove` (as três colunas nulas) / `test_put_troca_recongela` (o cadastro editado entre os PUTs aparece na cópia nova).
  - `test_faturamento_igual_ao_destinatario_422`.
  - `test_faturamento_inexistente_422` / `test_faturamento_inativo_409`.
  - `test_put_mesmo_vinculo_com_cadastro_desativado_mantem_copia`: 200, e a cópia continua a antiga.
  - `test_duplicar_leva_faturamento_sem_recongelar`: muda o cadastro e depois duplica; a cópia da nova é igual à da original.
  - `test_agente_pode_vincular_faturamento`: seguir `test_agente_propostas.py`.
  - `test_versao_guarda_faturamento`: `versoes[0].snapshot["faturamento_documento"]`.
  - `test_proposta_sem_faturamento_saida_inalterada`: `faturamento is None` e nenhuma chave nova no snapshot com valor diferente de `None`.
- [ ] **Step 2: Rodar** `pytest tests/test_propostas_faturamento.py -q`. Esperado: FAIL.
- [ ] **Step 3: Implementar** conforme as Interfaces e as regras acima.
- [ ] **Step 4: Rodar** `pytest tests/test_propostas_faturamento.py tests/test_propostas*.py tests/test_agente_*.py -q`. Esperado: PASS.
- [ ] **Step 5: Commit** `feat(propostas): faturamento em outro CNPJ vinculado a cadastro`.

### Task 3: Tiny — cadastro de faturamento sem `tiny_id`

**Files:**
- Modify: `backend/app/api/propostas.py`
- Test: `backend/tests/test_propostas_tiny_cliente.py`

**Interfaces:**
- Consumes: `proposta.faturar_cliente/faturar_empresa`, `_tiny_seguro`, `_tiny_cliente_seguro`.
- Produces: `def _agendar_faturamento_no_tiny(db, background_tasks, proposta) -> None`, chamada em `criar`, `atualizar` e `duplicar` da tela (nunca do agente).

Regra: integração ativa, cadastro existente, `tiny_id` nulo e `tiny_status != "erro"` → `tiny_status = "pendente"`, `tiny_erro = None`, commit e agenda (`sincronizar_cliente` / `sincronizar_empresa`). Caso contrário, nada.

- [ ] **Step 1: Testes que falham:**
  - `test_faturamento_cliente_sem_tiny_agenda`: `agendados["clientes"]` contém `b.id`.
  - `test_faturamento_empresa_sem_tiny_agenda`: contém `e.id` em `agendados["empresas"]`.
  - `test_faturamento_com_tiny_id_nao_agenda`.
  - `test_faturamento_em_erro_fica_como_esta`: `tiny_status == "erro"`, sem agendamento.
  - `test_agente_com_faturamento_nao_agenda`.
- [ ] **Step 2: Rodar** `pytest tests/test_propostas_tiny_cliente.py -q`. Esperado: FAIL.
- [ ] **Step 3: Implementar** `_agendar_faturamento_no_tiny`, no mesmo molde de `_agendar_cliente_no_tiny`.
- [ ] **Step 4: Rodar** de novo. Esperado: PASS.
- [ ] **Step 5: Commit** `feat(propostas): cadastro de faturamento vai para o Tiny`.

### Task 4: PDF — colunas e frase de faturamento

**Files:**
- Modify: `backend/app/core/proposta_pdf.py` (montagem do `bloco_endereco`, ~linhas 459–560)
- Test: `backend/tests/test_proposta_pdf.py`

**Interfaces:**
- Consumes: `proposta.faturamento` (cópia, com `inscricao_estadual`) e o destinatário já resolvido no PDF.
- Produces: `def _linhas_cadastro(copia: dict) -> str` (razão social, `CPF/CNPJ` formatado, IE, endereço/número/complemento, bairro, cidade/UF — CEP, fone, e-mail; cada linha só se houver valor) e `def _frase_faturamento(dest: dict|None, fat: dict) -> str`.

Regras (spec, seção PDF):
- Uma coluna por bloco presente, nesta ordem: **"Cliente (equipamentos)"**, **"Faturamento"** e **"Endereço de Entrega"**.
- Sem faturamento, o HTML do bloco é **idêntico** ao atual: título "Endereço do Cliente", e a tabela de duas colunas quando há entrega.
- Frase exata:
  `Os equipamentos desta proposta pertencem a <strong>{dest}</strong> ({ROT} {doc}). O faturamento será emitido em nome de <strong>{fat}</strong> ({ROT} {doc}).`
  `ROT` = "CNPJ" com 14 dígitos e "CPF" com 11. O parêntese some sem documento. Tudo escapado com `_esc`.

- [ ] **Step 1: Testes que falham** (no nível do HTML, como os testes existentes do arquivo):
  - `test_pdf_com_faturamento_tem_coluna_e_frase`: contém `Cliente (equipamentos)`, `Faturamento`, o CNPJ B formatado, `Insc. estadual` e a frase.
  - `test_pdf_com_faturamento_e_entrega_tres_colunas`: três `ec-cell`.
  - `test_pdf_frase_cpf_e_sem_documento`.
  - `test_pdf_sem_faturamento_identico`: HTML de uma proposta sem faturamento igual ao gerado antes da mudança. Guardar a saída atual como fixture primeiro, ou comparar com a montagem antiga extraída. Escolha de quem implementa.
- [ ] **Step 2: Rodar** `pytest tests/test_proposta_pdf.py -q`. Esperado: FAIL.
- [ ] **Step 3: Implementar.** Generalizar `endereco-tbl` para N colunas (largura `100%/N`) e pôr a frase num `div` destacado logo depois da tabela.
- [ ] **Step 4: Rodar** de novo. Esperado: PASS.
- [ ] **Step 5: Commit** `feat(propostas): PDF mostra o CNPJ de faturamento`.

### Task 5: TaskHS — linha na obs4 e reespelhamento nas fases 6/10

**Files:**
- Modify: `backend/app/core/taskhs.py` (`montar_obs_caixa`, `_sec_financeiro`), `backend/app/api/espelhamento.py` (`_montar_payload_caixa`), `backend/app/api/propostas.py`
- Test: `backend/tests/test_taskhs_caixa.py`, `backend/tests/test_ordens_taskhs.py`, `backend/tests/test_propostas_faturamento.py`

**Interfaces:**
- Produces: `montar_obs_caixa(..., faturamento: dict|None = None)` → `_sec_financeiro(..., faturamento=None)`. Com faturamento, a primeira linha do bloco é `FATURAR EM: {nome} — {ROT} {doc}`, antes de `Pagamento:`. Sem faturamento, nada muda.
- Produces: `def _reespelhar_caixas_da_proposta(db, background_tasks, proposta) -> None`, chamada em `criar`/`atualizar` (tela **e** agente) quando `proposta.faturamento_mudou`. Busca `Caixa` com `numero_proposta == proposta.numero` e `fase in (FASE_POSVENDAS, FASE_FINANCEIRO)` (constantes de `app/core/os_workflow.py`), e chama `agendar_espelhamento_caixa(db, background_tasks, caixa)`.
- `_montar_payload_caixa` passa `faturamento=p.faturamento` (o `p` já é carregado para o link).

- [ ] **Step 1: Testes que falham:**
  - `test_obs4_com_faturamento_primeira_linha` e `test_obs4_sem_faturamento_inalterada` (unitários, em `test_taskhs_caixa.py`).
  - `test_obs4_faturamento_pela_corrente_inteira` (em `test_ordens_taskhs.py`, no molde de `test_anexar_nota_fiscal_reagenda_card`): caixa na fase 10 com `numero_proposta` de uma proposta com faturamento. Uma ação HTTP que reagenda o card gera um payload com `obs4` começando por `FATURAR EM:`.
  - `test_mudar_faturamento_reespelha_caixa_na_fase_10` e `test_mudar_faturamento_nao_reespelha_caixa_na_fase_7`.
- [ ] **Step 2: Rodar** os três arquivos. Esperado: FAIL.
- [ ] **Step 3: Implementar** conforme as Interfaces.
- [ ] **Step 4: Rodar** `pytest tests/test_taskhs*.py tests/test_ordens_taskhs.py tests/test_propostas_faturamento.py -q`. Esperado: PASS.
- [ ] **Step 5: Commit** `feat(taskhs): obs do Financeiro mostra o CNPJ de faturamento`.

### Task 6: Frontend — seção "Faturar em outro CNPJ" no modal

**Files:**
- Create: `frontend/src/app/propostas/FaturamentoSecao.tsx`, `frontend/src/app/propostas/FaturamentoSecao.test.tsx`
- Modify: `frontend/src/app/propostas/api.ts` (tipos), `frontend/src/app/propostas/DestinatarioBusca.tsx` (`onCadastrarEmpresa` opcional; sem ele, nada de "Cadastrar empresa"), `frontend/src/app/propostas/PropostaModal.tsx`, `frontend/src/app/propostas/PropostaModal.test.tsx`

**Interfaces:**
- Produces (api.ts): `FaturamentoVinculo = { tipo: 'cliente' | 'empresa'; id: number }`. `Proposta` ganha `faturamento: (DestinatarioCopia & { inscricao_estadual?: string | null }) | null`, `faturar_cliente: number | null` e `faturar_empresa: number | null`. Os payloads de criar/atualizar ganham `faturamento?: FaturamentoVinculo | null`.
- Produces: `FaturamentoSecao({ valor, copia, orfa, destinatario, onChange })`, onde:
  - `valor: FaturamentoVinculo | null`;
  - `copia`: o resumo a mostrar;
  - `orfa: boolean`: tem cópia, mas a FK está nula;
  - `destinatario: { tipo, id } | null`;
  - `onChange(v: FaturamentoVinculo | null, resumo?)`.

Regras (spec, seção Modal):
- Checkbox "Faturar em outro CNPJ". Ligado, mostra a `DestinatarioBusca` sem cadastrar e, depois de escolher, um resumo só de leitura (nome, documento, cidade/UF) com o botão "trocar".
- Escolher o próprio destinatário mostra o aviso "O faturamento não pode ser o próprio destinatário" e não aceita a escolha.
- Ligado sem cadastro escolhido bloqueia o salvar com a mensagem "Escolha o cadastro de faturamento".
- Payload:
  - desligado → `faturamento: null`;
  - ligado → `{tipo, id}`;
  - **órfã que o usuário não tocou → o campo não vai no payload**.
- Órfã mostra o aviso "O cadastro de faturamento não existe mais — escolha outro ou desligue".
- Abrir uma proposta com `faturamento` liga o checkbox.
- Duplicar segue o que o servidor devolve; o modal não manda nada especial.

- [ ] **Step 1: Testes que falham** (`FaturamentoSecao.test.tsx` e `PropostaModal.test.tsx`):
  - `liga e escolhe cadastro → payload {tipo, id}`;
  - `desliga → payload faturamento null`;
  - `ligado sem escolha bloqueia salvar`;
  - `recusa o próprio destinatário`;
  - `órfã sem toque não envia o campo` (`expect('faturamento' in payload).toBe(false)`);
  - `abre proposta com faturamento com checkbox ligado`.
- [ ] **Step 2: Rodar** `npx vitest run src/app/propostas`. Esperado: FAIL.
- [ ] **Step 3: Implementar.** A seção fica logo abaixo do bloco do destinatário no `PropostaModal`.
- [ ] **Step 4: Rodar** `npx vitest run src/app/propostas && npm run lint && npx tsc -b --noEmit && npm run build`. Esperado: tudo verde.
- [ ] **Step 5: Commit** `feat(propostas): faturar em outro CNPJ no modal da proposta`.

### Task 7: Frontend — destaque na tela da caixa e confirmação ao faturar

**Files:**
- Modify: `frontend/src/app/caixas/PropostaCaixaCard.tsx`, `frontend/src/app/caixas/PropostaCaixaCard.test.tsx`

**Interfaces:**
- Consumes: `Proposta.faturamento` (Task 6); `GET /caixas/{id}/proposta` já devolve `PropostaOut`.

Regras (spec, "Onde o Financeiro vê"):
- Com faturamento, um bloco em cor de alerta (âmbar, não vermelho) no topo do card:
  - **"Faturar em outro CNPJ:"** {nome} — CNPJ {doc formatado} · IE {ie, se houver};
  - na linha de baixo: "Equipamentos de {destinatario.nome} — CNPJ {doc}".
- Com faturamento, "Marcar como Faturada" abre um `Modal` (de `components/ui/Modal.tsx`) com o texto "A nota foi emitida em {nome} — CNPJ {doc}?" e os botões "Confirmar" e "Cancelar". Só "Confirmar" chama `propostasApi.faturar`. Sem faturamento, o botão funciona como hoje (sem modal).

- [ ] **Step 1: Testes que falham:**
  - `mostra bloco de faturamento em outro CNPJ`;
  - `sem faturamento não mostra bloco`;
  - `faturar com faturamento pede confirmação e só chama api ao confirmar`;
  - `faturar sem faturamento chama api direto`.
- [ ] **Step 2: Rodar** `npx vitest run src/app/caixas/PropostaCaixaCard.test.tsx`. Esperado: FAIL.
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Rodar** `npx vitest run && npm run lint && npx tsc -b --noEmit && npm run build`. Esperado: verde.
- [ ] **Step 5: Commit** `feat(caixas): destaque do CNPJ de faturamento na caixa`.

### Task 8: Documentação e changelog

**Files:**
- Modify: `CLAUDE.md`, `frontend/src/app/changelog/data.ts`

- [ ] **Step 1: CLAUDE.md.**
  - Na seção "Empresas e destinatário da proposta", um parágrafo sobre o faturamento: FKs + cópia congelada; ausente ≠ `null` no PUT; mesmo vínculo inativo mantém a cópia; regras de caixa intocadas; obs4 e reespelhamento só nas fases 6/10.
  - No aviso do `unificar_clientes`, "14 colunas" vira **15**.
  - Em "Migrações Alembic", citar a `0035` como pendente em produção.
- [ ] **Step 2: Changelog.** Nova primeira entrada `v1.69.0`, "Proposta faturada em outro CNPJ", com os itens visíveis: modal, PDF, tela da caixa e confirmação, card do TaskHS.
- [ ] **Step 3: Verificação final.**
  - `cd backend && pytest -q`: só as 4 falhas de baseline.
  - `cd frontend && npm test && npm run lint && npx tsc -b --noEmit && npm run build`: verde.
- [ ] **Step 4: Commits** `docs(claude): faturamento em outro CNPJ e 0035` e `docs(changelog): v1.69.0 — proposta faturada em outro CNPJ`.
