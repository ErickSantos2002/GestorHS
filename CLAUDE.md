# CLAUDE.md

Guia para o Claude Code neste repositório. Detalhe longo (porquê, histórico de incidentes, procedimentos) fica em [docs/claude/](docs/claude/) — leia o arquivo do tema antes de mexer nele.

## O que é

GestorHS é o sistema de gestão de calibração de equipamentos (bafômetros) e ordens de serviço da **Health Safety**, substituindo o sistema legado. São **uma aplicação interna e uma consulta pública sobre uma única API**:

- **Interno** (`/app`) — equipe da Health Safety; login por e-mail + senha **ou "Entrar com Microsoft"** (SSO Entra ID, variáveis `MS_*`; vazio = desligado e o botão some). Só entra quem já tem `Usuario` cadastrado — não há provisionamento automático.
- **Consulta pública** (`/consulta`) — sem login; o cliente acha os certificados por CNPJ ou número de série. O portal do cliente (login, usuários, Solicitações) foi removido em dez/2026.

O idioma do domínio é **português** — nomes de modelos, rotas, variáveis e mensagens em PT-BR. Mantenha o padrão.

## Stack e estrutura

- `backend/` — Python 3.12 · FastAPI · SQLAlchemy 2 · Pydantic v2 · Alembic · Playwright (PDF). Um arquivo por modelo em `models/`, schemas em `schemas/`, routers em `api/` (registrados à mão em [main.py](backend/app/main.py) — router novo precisa do `include_router`), lógica pura em `core/` (sem I/O), integrações HTTP em `integrations/`, jobs de fundo em `tarefas/`, scripts em `scripts/`.
- `frontend/` — React 19 · TS · Vite 8 · Tailwind v4 · Vitest. Módulos por domínio em `src/app/<modulo>/`, consulta pública em `src/consulta/`, componentes comuns em `src/components/ui/`. Visual: design system da H&S, com tokens copiados em `src/design-system/` (**não editar**, ver [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md)); cor fora do padrão reprova em `cores-do-padrao.test.ts`. Rotas em [routes.tsx](frontend/src/app/routes.tsx) e [App.tsx](frontend/src/App.tsx) (`/app` e `/consulta` lazy-loaded).
- `docs/` — [DATABASE.md](docs/DATABASE.md), [ROADMAP.md](docs/ROADMAP.md), `operacao-*.md` (procedimentos de produção), contratos de integração, `superpowers/specs` e `plans`.

## Comandos

Backend (`backend/`):
```bash
source .venv/bin/activate
pytest -q                                        # todos os testes (SQLite in-memory, não toca no Postgres)
pytest tests/test_ordens_avancar.py::test_nome  # um teste
alembic upgrade head                             # aplica migrações (DATABASE_URL no .env)
alembic revision -m "descricao"                  # nova migração (padrão NNNN_descricao.py)
uvicorn app.main:app --reload                    # API em :8000 (Swagger em /docs)
python -m app.scripts.criar_usuario admin <senha> Administrador   # bootstrap de admin (idempotente)
```

Frontend (`frontend/`):
```bash
npm run dev                         # :5173
npm test                            # vitest run
npx vitest run src/lib/api.test.ts  # um arquivo
# Node 25+: rode com NODE_OPTIONS=--no-experimental-webstorage, senao ~80 testes de localStorage falham
npm run lint && npx tsc -b --noEmit && npm run build   # verificação completa antes de commitar frontend
```

`docker compose up -d` na raiz sobe só a API com hot-reload (Postgres remoto via `backend/.env`) — não serve neste PC Windows, que não tem Docker.

**Scripts de operação** (`python -m app.scripts.<nome>`): quase todos **simulam por padrão** e só gravam com `--aplicar`. Exceções perigosas:
- `enviar_atrasados_growthhs` só envia com `--enviar`, e rodar em duas datas diferentes **duplica card por cliente** — simule antes.
- `enviar_vencendo_growthhs` **envia por padrão** (use `--dry-run`); é idempotente por mês.

Lista completa, avisos e scripts de uso único: [docs/claude/scripts-operacao.md](docs/claude/scripts-operacao.md).

## Deploy e ambientes

- Easypanel na VPS `ssh hs-apps`. Produção (projeto `erick`): `erick_gestorhs-api`, `erick_gestorhs-sistema`, `erick_gestorhs-banco`, `erick_gestorhs-banco-antigo`. Homologação (projeto `erick-homo`): os mesmos nomes com prefixo `erick-homo_`.
- O build sai do Dockerfile. **Push na `main` não dispara deploy** (não há webhook) — o deploy é pelo Easypanel. Mexer no `requirements.txt` invalida o cache e refaz o `playwright install` (deploy bem mais lento).
- O frontend lê a URL da API em runtime de `/config.js` (`window.__API_URL__`) → `VITE_API_URL` → `http://localhost:8000`.
- Jobs de fundo rodam **dentro da API** (lifespan), não por cron, e nascem DESLIGADOS: `JOB_VENCENDO_ATIVO=true` (GrowthHS, dia 1 às 8h, [docs/operacao-growthhs-job-mensal.md](docs/operacao-growthhs-job-mensal.md)) e `JOB_TINY_ATIVO=true` (reenvio de pendentes ao Tiny a cada 10 min). Motivo: a máquina de desenvolvimento aponta para o banco de produção com chaves reais.
- Integrações nascem desligadas sem a variável: `TASKHS_BASE_URL`/`TASKHS_API_KEY`, `TASKHS_INBOUND_API_KEY` (vazia = 503), `TINY_TOKEN`, `HSOS_AGENTE_CHAVE_PUBLICA`, `MS_*`, `CERT_PUBLIC_BASE_URL`.

## Banco

- PostgreSQL 17 (`erick_gestorhs-banco`), schema em [docs/DATABASE.md](docs/DATABASE.md). `erick_gestorhs-banco-antigo` é a base do sistema legado (confirmar uso atual).
- Migrações Alembic `0001`–`0035`, todas aplicadas em produção. **Migração que o código exige entra em produção ANTES do deploy.** Histórico: [docs/claude/migracoes.md](docs/claude/migracoes.md).
- Regra da casa: **dado se altera pela API do sistema** (helper `~/projetos/apis/apis.py`, ver CLAUDE.md global) ou pelos scripts do repo; banco direto só para estrutura.
- Levante FK sempre por **`pg_constraint`** — `information_schema` devolve vazio e engana.
- Testes usam SQLite, que **ignora `FOR UPDATE`** e outras diferenças do Postgres: comportamento só do Postgres precisa de teste que compile no dialeto dele.

## Regras de negócio que mais quebram

### Workflow da OS — [docs/claude/workflow-os.md](docs/claude/workflow-os.md)
Grafo puro em [os_workflow.py](backend/app/core/os_workflow.py):
```
Recebido(4) → Laboratório(5) → Pós-Vendas(6) → Financeiro(10) → Preparando Retorno(7) → Finalizada(8)   (+ Cancelada(9))
```
- ⚠️ **O ID 10 vem antes de 7 e 8.** Nunca compare fases por ID cru nem escreva janela como lista literal: use `posicao()`/`ORDEM_FASES` (backend) e `posicaoFase()`/`posLaboratorio()` (frontend). Use as constantes `FASE_*` e `proxima_fase()`/`eh_ativa()`.
- **Caixa 100% Módulo** tem uma segunda rota (`PROXIMA_SO_MODULO`, pula o Pós-Vendas e fica **sem `aceite`**, de propósito). São **dois** mapas de transição. `caixa_pula_posvendas()` (`all`) ≠ `caixa_de_modulo()` (`any`) — perguntas diferentes, ver `fluxo_modulo`. "Phoebus" = `{36, 37}` e "Módulo" = `{47, 49}` (EBS incluído).
- **A OS anda pela CAIXA.** OS nunca fica sem caixa; tirar de uma caixa é mover. Cancelar uma OS sozinha, reabrir caixa encerrada (cria caixa nova) e separar OS em caixa nova têm regras próprias no doc.
- Espelhamento de calibração na frota só para OS que **têm** calibração (`"C" in tipos_para(ordem)`).

### Autorização — [docs/claude/agente-hsos.md](docs/claude/agente-hsos.md)
[deps.py](backend/app/api/deps.py): `get_current_usuario` e `require_funcao("Administrador", ...)` (funções em PT-BR). O espelho no frontend é [roles.ts](frontend/src/auth/roles.ts) — **mude os dois lados**. Token de agente do HS.OS (Guardi, `iss == "hsos"`, EdDSA) entra por **allowlist** em [core/agente.py](backend/app/core/agente.py); rota nova para o agente entra **nos dois** catálogos (aqui e no HS.OS) e `test_agente_capacidades.py` confere as funções.

### Certificados e manutenção — [docs/claude/certificados-manutencao.md](docs/claude/certificados-manutencao.md)
Motor em [certificado_gerar.py](backend/app/core/certificado_gerar.py) (tokens `[campo]`, overrides por OS em `ordens.cert_overrides`), PDF via Playwright. Modelo único de manutenção versionado em `docs/certificado-manutencao/` e publicado com `publicar_modelo_manutencao --aplicar` — não cole à mão na tela. Resumo da manutenção composto no servidor (`compor_resumo`) com espelho em `frontend/src/app/ordens/manutencao.ts`. Reutilize `status_calibracao()`.

### Nota fiscal — [docs/claude/nota-fiscal.md](docs/claude/nota-fiscal.md)
N por **caixa** (tabela `notas_fiscais`), anexo em lote que acumula, nas fases 10 e 7 (`FASES_NOTA`). ⚠️ `ordens.nota_fiscal*` estão **congeladas** — não volte a escrever nelas.

### Propostas, empresas e Tiny — [docs/claude/propostas-empresas-tiny.md](docs/claude/propostas-empresas-tiny.md)
Texto padrão só no servidor ([proposta_padrao.py](backend/app/core/proposta_padrao.py), fixture comparada byte a byte). `propostas.destinatario`/`faturamento` são cópias congeladas que só o servidor escreve; `cliente_override` está congelada. No Tiny, `contato.alterar.php` **apaga o que não for enviado** e não há ambiente de teste — testes nunca chamam a API real. Procedimentos: [operacao-empresas-migracao.md](docs/operacao-empresas-migracao.md), [operacao-tiny-empresas.md](docs/operacao-tiny-empresas.md).

### TaskHS e GrowthHS — [docs/claude/integracoes-taskhs-growthhs.md](docs/claude/integracoes-taskhs-growthhs.md)
- ⚠️ **Um card por CAIXA, nunca por OS**, nas duas integrações (best-effort via `BackgroundTasks`; rota nova chama `agendar_espelhamento_caixa`).
- Fora do board do TaskHS só a caixa 100% Módulo (`caixa_so_de_modulo`); o GrowthHS mantém o critério largo (`caixa_de_modulo`) — divergência intencional.
- Sincronizar card já despachado pela fase o **arrasta de volta**: use `sincronizar_taskhs_caixas --lista <id atual>`.
- `caixas.numero_proposta` vem de texto livre do GrowthHS e o inbound "Ganho" não confere o cliente.
- Inbound do TaskHS (`/integracao/taskhs/caixas/{id}/financeiro`) só para caixa com Phoebus; regra compartilhada com o GrowthHS em [avanco_inbound.py](backend/app/core/avanco_inbound.py).

### Histórico do cadastro — [docs/claude/historico-cadastro.md](docs/claude/historico-cadastro.md)
Gancho de sessão grava toda mudança de `Cliente`/`Empresa` em `cadastro_historico`. ⚠️ **SQL cru escapa do gancho** — altere pelo ORM ou use `enfileirar_manual`. Rota que escreve cadastro declara a origem com `definir_contexto(...)`. Não é best-effort.

### Consulta pública — [docs/claude/consulta-publica.md](docs/claude/consulta-publica.md)
Só certificados de OS nas fases `{6, 10, 7, 8}` (allowlist explícita). Limite por IP em memória ([limite_ip.py](backend/app/core/limite_ip.py)); `X-Forwarded-For` só confiável atrás do Traefik, usando a **última** entrada.

### Outros
- **Exportação Excel**: motor em [planilha.py](backend/app/core/planilha.py), colunas em [exportacoes.py](backend/app/core/exportacoes.py); cada `GET .../exportar` reaproveita o `_query_*` da listagem. Botão: [BotaoExportar.tsx](frontend/src/components/ui/BotaoExportar.tsx).
- **Cliente HTTP do frontend**: [api.ts](frontend/src/lib/api.ts) com refresh single-flight (`refreshOnce`) no 401.
- **Unificar clientes duplicados**: [docs/operacao-unificar-clientes-duplicados.md](docs/operacao-unificar-clientes-duplicados.md).

## Testes

Backend com SQLite in-memory ([conftest.py](backend/conftest.py)), arquivos `tests/test_<modulo>.py`. Frontend com Vitest + Testing Library, `*.test.ts(x)` ao lado do arquivo.

## Changelog, commits e git

- Changelog visível ao usuário editado à mão em [data.ts](frontend/src/app/changelog/data.ts) (mais nova primeiro; a primeira entrada é a versão atual). Atualize ao fechar release com mudança visível.
- Commits em Conventional Commits, **português sem acentos (ASCII)**, uma linha só, sem corpo e sem trailer de co-autor: `tipo(escopo): descricao no imperativo`. Tipos: `feat`, `fix`, `docs`, `refactor`. Escopos comuns: `cert`, `frota`, `ux`, `ui`, `changelog`, `plan`, `spec`.
- Fluxo de entrega: `docs(spec)` (em `docs/superpowers/specs/`) → `docs(plan)` (em `docs/superpowers/plans/`) → `feat`/`fix` (backend → frontend) → `docs(changelog): vX.Y.Z — ...` com bump em `data.ts`.
- **Git da casa: equipe pequena, commit e push direto na `main`, sem branch nem PR.**

## Ferramentas do Claude Code

superpowers (specs/plans), context7 (docs das libs de ponta), LSP, code-review, playwright, commit-commands. Detalhes: [docs/claude/ferramentas-claude.md](docs/claude/ferramentas-claude.md).
