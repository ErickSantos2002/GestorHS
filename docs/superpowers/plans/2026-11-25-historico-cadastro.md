# Histórico do Cadastro (Cliente e Empresa) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Toda criação, alteração, exclusão e unificação de `Cliente`/`Empresa` gera um registro em `cadastro_historico` (quem, quando, origem, diff campo a campo), visível numa linha do tempo com o endereço anterior → novo em destaque.

**Architecture:** O núcleo puro (`core/historico_cadastro.py`) calcula o snapshot e o diff. Um listener global do SQLAlchemy na classe `Session` (`models/historico_eventos.py`) acumula o diff em `session.info` a cada flush e grava **uma linha por cadastro por transação** no `before_commit`. As rotas só declaram o contexto (usuário e origem). Dois GETs servem a lista, e um componente React compartilhado a desenha.

**Tech Stack:** FastAPI, SQLAlchemy 2 (eventos `before_flush`/`before_commit`/`after_soft_rollback`), Alembic, React 19 + TS, Vitest.

**Spec:** `docs/superpowers/specs/2026-11-25-historico-cadastro-design.md`

## Global Constraints

- Código, nomes e mensagens em PT-BR. Commits em PT-BR **sem acentos**, uma linha, `tipo(escopo): ...`, sem corpo e sem trailer de co-autor (CLAUDE.md do repo).
- Branch: `feat/historico-cadastro` (já criada). Nada de push sem o Erick pedir.
- Campos ignorados no diff: `tiny_id`, `tiny_status`, `tiny_erro`, `tiny_em`, `created_at`, `updated_at` (e `id`).
- `None` e `""` (e string só com espaços) contam como iguais.
- Falha ao gravar o histórico derruba a transação inteira: nada de `try/except` engolindo.
- Sem contexto declarado: `origem = "desconhecida"`, `usuario = NULL`, e o registro **é gravado**.
- `cadastro_id` **sem FK**. `usuario` com FK `usuarios.id ON DELETE SET NULL`.
- `acao` ∈ `criado | alterado | excluido | unificado`; `tipo` ∈ `cliente | empresa` (ambos CHECK).
- Leitura: `get_current_usuario` (qualquer interno). Fora do allowlist do agente (403 automático).
- Verificação do backend: `cd backend && source .venv/bin/activate && pytest -q`. Há **4 falhas pré-existentes** nesta máquina (memória `gestorhs-falhas-teste-preexistentes`): compare com a baseline da `main` antes de chamar algo de regressão.
- Verificação do frontend: `cd frontend && npm run lint && npx tsc -b --noEmit && npm run build && npm test`.

## Review Focus

1. **Cadastro anterior ao deploy (sem registro `criado`)** cujo endereço muda uma vez: a tela precisa mostrar o endereço anterior **completo**, reconstruído a partir do cadastro atual desfazendo os diffs do mais novo para o mais antigo (Task 6, `test_reconstroi_sem_criado`).
2. **Atributo expirado antes do `setattr`** (sessão que já deu commit e reaproveita o objeto, como o `db_session` dos testes ou o `agendar_tiny`): `history.deleted` vem vazio e o "antes" se perderia. O gancho usa `load_history()` (Task 2, `test_antes_de_atributo_expirado`).
3. **Commit que falha** (documento duplicado → `IntegrityError` → rollback, ou o retry de `criar_proposta`): nenhuma linha, e o diff pendente **não** vaza para o próximo commit bem-sucedido (Task 2, `test_rollback_descarta_pendente`; Task 3, `test_proposta_retry_origem_final`).
4. **`Cliente.datcad` é `Date`**: o snapshot precisa serializar em ISO, senão a coluna JSON estoura na criação (Task 1, `test_snapshot_serializa_data`).
5. **Modal que manda `""` em campo nulo**: não gera registro falso (Task 2, `test_vazio_igual_nulo_nao_gera`).

---

### Task 1: Modelo, migração 0034 e núcleo puro do diff

**Files:**
- Create: `backend/app/models/cadastro_historico.py`
- Modify: `backend/app/models/__init__.py` (importar e exportar `CadastroHistorico`)
- Create: `backend/alembic/versions/0034_cadastro_historico.py`
- Create: `backend/app/core/historico_cadastro.py`
- Test: `backend/tests/test_historico_cadastro_core.py`

**Interfaces:**
- Produces:
  - `CadastroHistorico` com as colunas `id, tipo, cadastro_id, acao, quando, usuario, usuario_nome, origem, alteracoes`, como na tabela da spec (`alteracoes` é `JSON`, `quando` é `DateTime(timezone=True)` com default `now(utc)`) e com índice `ix_cadastro_historico_tipo_cadastro_quando` em `(tipo, cadastro_id, quando)`.
  - `CAMPOS_IGNORADOS: frozenset[str]`.
  - `campos_monitorados(modelo) -> list[str]`: as colunas do mapper menos as ignoradas.
  - `normalizar(v) -> Any`: `""`/só espaços → `None`; `date`/`datetime` → `isoformat()`; o resto passa como está.
  - `snapshot(obj) -> dict[str, Any]`: os valores normalizados dos campos monitorados.
  - `diff(antes: dict, depois: dict) -> dict[str, list]`: `{campo: [antes, depois]}` só onde os normalizados diferem; uma chave ausente conta como `None`.
  - `tipo_de(obj) -> str | None`: `"cliente"`, `"empresa"` ou `None`.

- [ ] **Step 1: Escrever os testes**
  - `test_campos_ignora_tecnicos`: `"tiny_status"`, `"updated_at"` e `"id"` estão fora de `campos_monitorados(Empresa)`; `"endereco"` e `"cliente"` estão dentro.
  - `test_diff_vazio_igual_nulo`: `diff({"bairro": None}, {"bairro": ""}) == {}`.
  - `test_diff_detecta_mudanca`: `diff({"cep": "29000000"}, {"cep": "29168000"}) == {"cep": ["29000000", "29168000"]}`.
  - `test_snapshot_serializa_data`: `Cliente(nome="X", datcad=date(2026, 11, 25))`, e `snapshot(c)["datcad"] == "2026-11-25"`; `json.dumps(snapshot(c))` não levanta.
- [ ] **Step 2:** `pytest tests/test_historico_cadastro_core.py -v` → FAIL (módulo inexistente).
- [ ] **Step 3: Implementar o modelo, o núcleo e a migração `0034`**
  - A migração tem `down_revision` = a revisão da `0033_funcao_consulta`.
  - Ela cria a tabela, os dois CHECKs (`ck_cadastro_historico_tipo`, `ck_cadastro_historico_acao`) e o índice, e só acrescenta.
  - O `downgrade` faz `drop_table`.
- [ ] **Step 4:** `pytest tests/test_historico_cadastro_core.py -v` → PASS.
- [ ] **Step 5:** commit: `feat(historico): tabela cadastro_historico e nucleo do diff`.

### Task 2: Gancho de sessão (acumula por flush, grava por transação)

**Files:**
- Create: `backend/app/models/historico_eventos.py`
- Modify: `backend/app/models/__init__.py` (o `import app.models.historico_eventos` registra os listeners; precisa valer em API, scripts e testes)
- Test: `backend/tests/test_historico_cadastro_eventos.py` (usa `db_session` direto, sem HTTP)

**Interfaces:**
- Consumes: Task 1 (`snapshot`, `diff`, `campos_monitorados`, `tipo_de`, `CadastroHistorico`).
- Produces:
  - `definir_contexto(db: Session, usuario: Usuario | None, origem: str | Callable[[], str]) -> None`: grava em `db.info["historico_ctx"]`. O `usuario_nome` é `f"{u.nome} via {bot}"` quando `via_agente(u)`; senão, `u.nome`. Importar `via_agente` de `app.api.deps` cria um ciclo, então leia `getattr(u, "via_agente", None)`.
  - `definir_origem(db: Session, origem: str | Callable[[], str]) -> None`: troca só a origem, mantendo o usuário.
  - `marcar_unificacao(db: Session, sobrevivente_id: int, absorvido: Cliente) -> None`: usada pela Task 4.

**Comportamento:**
- **`before_flush`.** Para cada `Cliente`/`Empresa`:
  - Em `session.new`: pendente `criado`, chave `id(obj)`.
  - Em `session.dirty`: pendente `alterado`. Para cada campo monitorado, `inspect(obj).attrs[c].load_history()`. Se `has_changes()`, o `antes` vem de `deleted[0]` (ou `None`) e só é gravado na **primeira** vez (`setdefault`); o `depois` vem de `added[0]` e é sempre sobrescrito.
  - Em `session.deleted`: pendente `excluido`, com `antes = snapshot(obj)`.
  - A chave `(tipo, cadastro_id)` em `db.info["historico_suprimir"]` não gera `excluido`.
- **`before_commit`.** Primeiro `session.flush()`, para que as alterações ainda não enviadas passem pelo `before_flush`. Depois, para cada pendente, monta `alteracoes`:
  - `criado`: `{c: [None, v]}` para cada `v` não nulo de `snapshot(obj)`.
  - `alterado`: `diff`. Se der vazio, nada é gravado.
  - `excluido`: `{c: [v, None]}` para os valores não nulos.
  - Em `Empresa.cliente`, cada lado não nulo vira `{"id": x, "nome": <Cliente.nome>}`, resolvido com `session.get` dentro de `no_autoflush`.
  - Em seguida faz `session.add(CadastroHistorico(...))`, com origem e usuário do contexto. Se a origem for callable, chama nesse momento. Sem contexto: `"desconhecida"`/`None`.
  - Por fim, limpa os pendentes e `historico_suprimir`. **O contexto fica**, e cada rota redeclara o seu.
- **`after_soft_rollback`.** Limpa os pendentes e `historico_suprimir`.
- **Filtro.** O gancho ignora qualquer objeto que não seja `Cliente`/`Empresa`, inclusive `CadastroHistorico`.

- [ ] **Step 1: Escrever os testes**
  - `test_criacao_gera_criado`: o cliente com `endereco="Rua A"` gera 1 linha `criado` com `alteracoes["endereco"] == [None, "Rua A"]` e `cadastro_id == c.id`.
  - `test_alteracao_gera_diff`: muda `municipio` e `cep` e dá commit. A linha `alterado` tem exatamente essas 2 chaves.
  - `test_vazio_igual_nulo_nao_gera`: `bairro` é `None` e passa a `""`. Commit não gera nenhuma linha.
  - `test_so_tiny_nao_gera`: mudar só `tiny_status` não gera linha.
  - `test_varios_flushes_uma_linha`: muda `endereco`, faz `flush`, muda `bairro`, faz `commit`. Gera **1** linha com as 2 chaves.
  - `test_volta_ao_original_nao_gera`: `cep` vai de A para B, `flush`, volta de B para A, `commit`. Nenhuma linha.
  - `test_antes_de_atributo_expirado`: commit, depois `db.expire(c)`, depois `c.endereco = "Nova"`, depois commit. `alteracoes["endereco"][0]` é o valor antigo.
  - `test_rollback_descarta_pendente`: muda `endereco`, faz `rollback`, muda `obs`, faz commit. A linha só tem `obs`.
  - `test_exclusao_gera_excluido`: `db.delete(c)` e commit. A linha `excluido` guarda o último `endereco` em `[valor, None]`.
  - `test_sem_contexto_desconhecida`: `origem == "desconhecida"` e `usuario is None`.
  - `test_contexto_e_origem_callable`: `definir_contexto(db, usuario_admin, lambda: "Proposta 7")`. A linha tem `origem == "Proposta 7"` e `usuario_nome == usuario_admin.nome`.
  - `test_contexto_agente`: um usuário com `via_agente = "guardi"` gera `usuario_nome == f"{nome} via guardi"`.
  - `test_matriz_com_nome`: a empresa troca de matriz (cliente 1 "Grupo X" para cliente 2 "Grupo Y"). `alteracoes["cliente"] == [{"id": 1, "nome": "Grupo X"}, {"id": 2, "nome": "Grupo Y"}]`.
- [ ] **Step 2:** `pytest tests/test_historico_cadastro_eventos.py -v` → FAIL.
- [ ] **Step 3:** implementar `historico_eventos.py`.
- [ ] **Step 4:** rodar o arquivo e depois a suíte inteira (`pytest -q`). O gancho é global: confira que nenhum teste antes verde quebrou, contra a baseline das 4 falhas pré-existentes.
- [ ] **Step 5:** commit: `feat(historico): gancho de sessao registra alteracoes de cliente e empresa`.

### Task 3: Contexto nas rotas (Clientes, Empresas, Proposta)

**Files:**
- Modify:
  - `backend/app/api/clientes.py`: `criar`, `atualizar` e `excluir` passam a nomear o usuário (`usuario: Usuario = Depends(...)`) e chamam `definir_contexto(db, usuario, "Tela de Clientes")` antes de gravar.
  - `backend/app/api/empresas.py`: `criar`, `atualizar`, `desativar`, `reativar` → `"Tela de Empresas"`.
  - `backend/app/api/propostas.py`: `criar`, `atualizar` e `duplicar` (este último também, pelo `tiny_status`) chamam `definir_contexto(db, usuario, "Proposta nova")`.
  - `backend/app/core/proposta_servico.py`: no início de `_aplicar_destinatario`, `definir_origem(db, lambda: f"Proposta {proposta.numero}" if proposta.numero else "Proposta nova")`.
- Test: `backend/tests/test_historico_cadastro_rotas.py`

**Interfaces:**
- Consumes: Task 2 (`definir_contexto`, `definir_origem`).

- [ ] **Step 1: Escrever os testes (HTTP, fixtures do `conftest.py`)**
  - `test_patch_cliente_registra_tela`: `PATCH /clientes/{id}` com `{"endereco": "Av B"}` gera uma linha com `origem == "Tela de Clientes"`, `usuario` igual ao id do usuário logado e `alteracoes["endereco"][1] == "Av B"`.
  - `test_put_empresa_registra_tela`: `PUT /empresas/{id}` trocando `cep` gera `origem == "Tela de Empresas"`.
  - `test_proposta_cliente_registra_numero`: `POST /propostas` com o bloco `destinatario` do cliente e endereço novo gera `origem == f"Proposta {numero_devolvido}"`.
  - `test_proposta_empresa_existente`: o mesmo, para `tipo="empresa"`.
  - `test_proposta_nova_empresa_gera_criado`: `nova_empresa` gera uma linha `criado` para a Empresa, com origem `Proposta N`.
  - `test_duplicar_nao_gera_alterado`: duplicar não cria linha `alterado` com campos de cadastro.
  - `test_proposta_retry_origem_final`: com `monkeypatch` em `ps.proximo_numero`, a primeira tentativa colide com um número existente e a segunda passa. Sai 1 linha, e a origem cita o número **final**.
  - `test_delete_cliente_registra_excluido`: `DELETE /clientes/{id}` como admin gera `excluido` com origem `Tela de Clientes`.
- [ ] **Step 2:** rodar → FAIL nas origens (`"desconhecida"`).
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** rodar o arquivo e `pytest -q`.
- [ ] **Step 5:** commit: `feat(historico): rotas de cliente, empresa e proposta declaram a origem`.

### Task 4: Unificação de clientes leva o histórico

**Files:**
- Modify: `backend/app/models/historico_eventos.py` (implementar `marcar_unificacao`)
- Modify:
  - `backend/app/scripts/unificar_clientes.py`: em `aplicar`, chamar `marcar_unificacao(db, s.id, absorvido)` antes de `db.delete(absorvido)`.
  - No `main`, `definir_contexto(db, None, "Script unificar_clientes")`.
- Test: `backend/tests/test_unificar_clientes.py` (acrescentar)

**Comportamento de `marcar_unificacao`:**
1. `db.execute(update(CadastroHistorico).where(tipo == "cliente", cadastro_id == absorvido.id).values(cadastro_id=sobrevivente_id))`.
2. Acrescentar `("cliente", absorvido.id)` a `historico_suprimir`.
3. Enfileirar um pendente `unificado` para `("cliente", sobrevivente_id)` com `alteracoes = {c: [v, None]}` do `snapshot(absorvido)`. A origem desse registro é a do contexto, mais o sufixo `f" (absorveu #{absorvido.id} — {absorvido.nome})"`.

- [ ] **Step 1: Escrever os testes**
  - `test_unificar_move_historico`: o absorvido tem 1 linha `alterado`. Depois de `aplicar`, a linha tem `cadastro_id == sobrevivente.id`; não existe `excluido` para o absorvido; existe 1 `unificado` no sobrevivente com o `endereco` do absorvido em `[valor, None]` e a origem contendo `absorveu #<id>`.
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** rodar `test_unificar_clientes.py` inteiro → PASS, sem regressão nos testes antigos do script.
- [ ] **Step 5:** commit: `feat(historico): unificar_clientes leva o historico do absorvido`.

### Task 5: Endpoints de leitura

**Files:**
- Create: `backend/app/schemas/cadastro_historico.py` (`HistoricoOut`: `id, acao, quando, usuario_nome, origem, alteracoes: dict[str, list]`)
- Modify:
  - `backend/app/api/clientes.py`: `GET /clientes/{cliente_id}/historico`.
  - `backend/app/api/empresas.py`: `GET /empresas/{empresa_id}/historico`.
- Test: `backend/tests/test_historico_cadastro_rotas.py` (acrescentar)

**Interfaces:**
- Produces: as duas rotas devolvem `list[HistoricoOut]`, ordenada por `quando` desc e depois `id` desc. Cadastro inexistente devolve 404 (`"não encontrado"`, como o `obter`). Dependência: `get_current_usuario`.

- [ ] **Step 1: Escrever os testes**
  - `test_get_historico_ordem_desc`: 2 alterações → `[0]` é a mais nova.
  - `test_get_historico_404`.
  - `test_get_historico_agente_403`: com `client_agente`, `GET /clientes/{id}/historico` dá 403.
  - `test_get_historico_empresa`.
- [ ] **Step 2:** rodar → FAIL (404 na rota).
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** rodar o arquivo, `test_funcao_consulta.py` e `test_agente_capacidades.py` → PASS.
- [ ] **Step 5:** commit: `feat(historico): GET do historico de cliente e empresa`.

### Task 6: Tela — linha do tempo com endereço em destaque

**Files:**
- Create: `frontend/src/app/historico/historico.ts`, com `RegistroHistorico`, `CAMPOS_ENDERECO`, `ROTULOS: Record<string, string>`, `linhaEndereco` e `enderecosPorRegistro`.
- Create: `frontend/src/app/historico/historico.test.ts`
- Create: `frontend/src/app/historico/HistoricoCadastro.tsx` (`props: { carregar: () => Promise<RegistroHistorico[]>; atual: Record<string, unknown> }`)
- Create: `frontend/src/app/historico/HistoricoCadastro.test.tsx`
- Create: `frontend/src/app/clientes/ClienteHistoricoTab.tsx`, que usa `useCliente()`.
- Modify:
  - `frontend/src/app/clientes/api.ts` e `frontend/src/app/empresas/api.ts`: `historico(id): Promise<RegistroHistorico[]>`.
  - `frontend/src/app/clientes/ClienteLayout.tsx`: NavLink "Histórico".
  - `frontend/src/app/routes.tsx`: `<Route path="historico" element={<ClienteHistoricoTab />} />` dentro de `clientes/:id`.
  - `frontend/src/app/empresas/EmpresasPage.tsx`: `IconButton` "Histórico" na linha, que abre um `Drawer` com `<HistoricoCadastro>`.

**Interfaces:**
- `CAMPOS_ENDERECO = ['endereco', 'numero', 'complemento', 'bairro', 'municipio', 'estado', 'cep']`
- `linhaEndereco(e: Record<string, unknown>): string`. Formato: `Endereco, numero complemento - bairro, municipio/UF CEP 00000-000`, pulando as partes vazias. Sem nenhuma parte, devolve `"—"`.
- `enderecosPorRegistro(atual, registros): Map<number, { antes: string | null; depois: string | null }>`
  - Entram só os registros que mexem em algum campo de `CAMPOS_ENDERECO`.
  - **Algoritmo:** `estado = {...atual}`. Percorrer os registros do mais novo para o mais antigo (ordem da API):
    - `alterado`: `depois = linhaEndereco(estado)`; aplicar o `antes` de cada campo alterado em `estado`; `antes = linhaEndereco(estado)`.
    - `criado`: `antes = null`, `depois = linhaEndereco(estado)`.
    - `unificado`: `antes = linhaEndereco` dos valores `[0]` do próprio registro, `depois = null`, e **não** mexe em `estado`.
    - `excluido`: ignorado (não aparece).
- Rótulo de `cliente` (matriz): `"Matriz"`. Valor `{id, nome}` exibido como `nome (#id)`. `cgc`/`cpf` têm o rótulo `"Documento"`.
- Data e hora em `America/Sao_Paulo`, `dd/mm/aaaa hh:mm`.
- Cartão `unificado`: título "Absorveu outro cadastro", a origem e o endereço do absorvido.

- [ ] **Step 1: Escrever os testes de `historico.test.ts`**
  - `test_reconstroi_sem_criado`: o atual é `{endereco: "Av B", numero: "2500", municipio: "Serra", estado: "ES"}` e há 1 registro `alterado` com `{endereco: ["Rua A", "Av B"], municipio: ["Vitória", "Serra"]}`. Sai `antes === "Rua A, 2500, Vitória/ES"` e `depois === "Av B, 2500, Serra/ES"`.
  - `test_duas_mudancas_encadeadas`: são 3 endereços ao longo de 2 registros, e o `antes` do mais novo é igual ao `depois` do mais antigo.
  - `test_ignora_registro_sem_endereco`: um registro só de `email` não entra no Map.
  - `test_linha_endereco_vazio`: `linhaEndereco({}) === "—"`.
- [ ] **Step 2: Escrever os testes de `HistoricoCadastro.test.tsx`**
  - Renderiza o bloco "ENDEREÇO" com o antes → depois e a linha `Telefone: X → Y`.
  - Lista vazia mostra "Nenhuma alteração registrada desde a ativação do histórico."
- [ ] **Step 3:** `npx vitest run src/app/historico` → FAIL.
- [ ] **Step 4:** implementar, seguindo o visual das abas e cartões existentes (`ClienteLayout`, classes `bg-background-surface`/`border-border`).
- [ ] **Step 5:** `npm run lint && npx tsc -b --noEmit && npm run build && npm test` → PASS.
- [ ] **Step 6:** commit: `feat(historico): aba de historico no cliente e na empresa`.

### Task 7: Documentação e changelog

**Files:**
- Modify: `CLAUDE.md`
  - Nova subseção `### Histórico do cadastro` em Arquitetura. Ela diz:
    - que o histórico é automático pelo gancho em `models/historico_eventos.py`;
    - que o SQL cru escapa dele;
    - que é uma linha por transação;
    - que `cadastro_id` é sem FK de propósito;
    - que rota nova deve declarar a origem com `definir_contexto`;
    - que `unificar_clientes` leva o histórico do absorvido.
  - Na seção de Migrações, citar a `0034`.
- Modify: `frontend/src/app/changelog/data.ts`: entrada `1.68.0`, data `25/11/2026`, tipo `novidade`, texto: "Histórico de alterações no cadastro de clientes e empresas: toda mudança (pela tela ou pela proposta) fica registrada com quem alterou, quando e o valor anterior — os endereços antigos aparecem em destaque na aba Histórico."

- [ ] **Step 1:** editar os dois arquivos.
- [ ] **Step 2:** `cd frontend && npm test -- src/app/changelog` (se houver teste) e `npm run build` → PASS.
- [ ] **Step 3:** commits:
  - `docs(historico): historico do cadastro no CLAUDE.md`;
  - `docs(changelog): v1.68.0 — historico de alteracoes do cadastro`.

**Pós-merge (fora do plano, com o Erick):** aplicar a `0034` em produção **antes** do deploy. Sem a tabela, todo commit que toque em Cliente/Empresa estoura, porque o histórico não é best-effort.
