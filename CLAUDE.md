# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## O que é

GestorHS é o sistema de gestão de calibração de equipamentos (bafômetros) e ordens de serviço da **Health Safety**, substituindo o sistema legado. São **uma aplicação interna e uma consulta pública sobre uma única API**:

- **Interno** (`/app`) — equipe da Health Safety; login por e-mail + senha **ou "Entrar com Microsoft"** (SSO Entra ID, `MS_*` no `.env`; vazio = desligado e o botão some). Só entra quem já tem `Usuario` cadastrado — não há provisionamento automático.
- **Consulta pública** (`/consulta`) — sem login; o cliente acha os certificados por CNPJ ou número de série. O portal do cliente (login, usuários, Solicitações) foi removido em dez/2026.

O idioma do domínio é **português** — nomes de modelos, rotas, variáveis e mensagens são em PT-BR. Mantenha esse padrão ao escrever código novo.

## Comandos

### Backend (`backend/`, Python 3.12 · FastAPI · SQLAlchemy 2)
```bash
source .venv/bin/activate                       # venv local
pytest -q                                        # todos os testes (SQLite in-memory, não toca no Postgres)
pytest tests/test_ordens_avancar.py             # um arquivo
pytest tests/test_ordens_avancar.py::test_nome  # um teste
alembic upgrade head                             # aplica migrações no Postgres (DATABASE_URL no .env)
alembic revision -m "descricao"                  # nova migração
uvicorn app.main:app --reload                    # API em :8000 (Swagger em /docs)
python -m app.scripts.criar_usuario admin <senha> Administrador   # bootstrap de admin (idempotente)
python -m app.scripts.enviar_atrasados_growthhs                   # SIMULA a carga de vencidos (padrao: nao envia)
python -m app.scripts.enviar_atrasados_growthhs --enviar          # carga real no GrowthHS (ver aviso abaixo)
python -m app.scripts.enviar_vencendo_growthhs --dry-run          # SIMULA o job mensal (mes corrente + seguinte)
python -m app.scripts.enviar_vencendo_growthhs                    # roda o job mensal a mao
python -m app.scripts.publicar_modelo_manutencao                 # compara o modelo do relatorio com o banco (--aplicar grava)
python -m app.scripts.unificar_clientes --cgc <cnpj>              # unifica cadastro duplicado do mesmo CNPJ (--aplicar grava)
python -m app.scripts.renumerar_patrimonios --cliente <id>        # resolve patrimonio repetido na frota (--aplicar grava)
python -m app.scripts.migrar_filiais_propostas                     # SIMULA: congela propostas antigas e cria filiais (--aplicar grava)
python -m app.scripts.enviar_empresas_tiny                          # SIMULA: acerta as empresas no Tiny (--aplicar grava)
python -m app.scripts.enviar_clientes_tiny                          # SIMULA: garante no Tiny os clientes com proposta (--aplicar grava)
python -m app.scripts.corrigir_proposta_caixa --caixa <id> --proposta <numero>   # SIMULA: aponta a caixa para a proposta certa (--aplicar grava)
python -m app.scripts.mover_phoebus_posvendas                        # SIMULA: manda para o Financeiro as caixas de Phoebus paradas em Pos-Vendas (--aplicar grava)
python -m app.scripts.finalizar_caixas_phoebus --excluir 1051,1049   # SIMULA: encerra caixa de Phoebus ja despachada, sem nota/rastreio (--aplicar grava; --caixas/--marcador restringem)
python -m app.scripts.reverter_posvendas_phoebus_modulo              # SIMULA: devolve ao Pos-Vendas a caixa de Phoebus+Modulo do backfill (--aplicar grava)
```

> ⚠️ **`enviar_atrasados_growthhs` nao envia nada sem `--enviar`.** A chave do card e
> `{cliente_id}:{data_da_carga}`, entao rodar a carga em **duas datas diferentes cria um card
> duplicado por cliente** — e o GrowthHS nao expoe leitura para o script detectar isso. Rode
> sem a flag primeiro, confira o resumo e o CSV de pendencias, e so entao use `--enviar`.

> ℹ️ **`enviar_vencendo_growthhs` ENVIA por padrao** (use `--dry-run` para simular) — o inverso
> do script de atrasados, de proposito. A chave e `{cliente_id}:{YYYY-MM}`, que **nao muda
> com a data da execucao**, entao repetir devolve `created: false` e nao duplica; alem disso o
> agendamento chama esse mesmo caminho, e um default que nao envia viraria um job inutil em
> silencio.

> ℹ️ **CNPJ duplicado: `unificar_clientes` simula por padrao** (`--aplicar` grava). Duplicado
> e' o **CNPJ inteiro** repetido — matriz e filial tem CNPJs diferentes com a mesma raiz e sao
> clientes de verdade (a Fertilizantes Tocantins tem 7 cadastros na raiz `05571228`). O script
> reaponta as **15 colunas** que apontam para `clientes.id` — levantadas por `pg_constraint`, e
> ele **recusa** se achar FK fora da lista — e so entao apaga o absorvido. Junte
> `--renumerar-patrimonios`: as duas numeracoes comecavam em 1 e a frota unificada fica com
> patrimonio repetido. Os **17 pares** da base foram unificados em 11/09/2026 — cadastro novo
> duplicado continua aparecendo, entao rode a consulta da doc de vez em quando. Procedimento inteiro
> em [docs/operacao-unificar-clientes-duplicados.md](docs/operacao-unificar-clientes-duplicados.md).

> ℹ️ **O job de vencendo roda sozinho dentro da API**, nao por cron: `app/tarefas/vencendo.py`
> cria uma task de fundo no lifespan que dispara **todo dia 1 as 8h** (fuso de SP) sobre o
> **mes corrente + o mes seguinte** — um card por CLIENTE por mes. Nasce DESLIGADO — ligue com
> `JOB_VENCENDO_ATIVO=true` no ambiente. Motivo do padrao: a maquina de desenvolvimento aponta
> para o banco de producao com a chave real. Detalhes em
> [docs/operacao-growthhs-job-mensal.md](docs/operacao-growthhs-job-mensal.md).

### Frontend (`frontend/`, React 19 · TS · Vite 8 · Tailwind v4)
```bash
npm run dev                              # :5173
npm test                                 # vitest run (todos)
npx vitest run src/lib/api.test.ts       # um arquivo
npm run lint                             # eslint
npm run build                            # tsc -b && vite build (checagem de tipos + build)
```

Verificação completa antes de commitar frontend: `npm run lint && npx tsc -b --noEmit && npm run build`.

### Docker
`docker compose up -d` na raiz sobe **só a API** com hot-reload (o PostgreSQL é remoto, configurado em `backend/.env`).

> ℹ️ **`openpyxl` entrou no `requirements.txt` em ago/2026** (exportação para Excel). O deploy
> no EasyPanel builda a partir do Dockerfile, então a dependência entra sozinha: mexer no
> `requirements.txt` invalida o cache da camada de `pip install`. **Efeito colateral a esperar:**
> a camada seguinte é o `playwright install --with-deps chromium`, que também perde o cache e
> baixa o Chromium de novo — esse deploy demora bem mais que o normal. Em fluxo que só faça
> `pull` de imagem pronta + restart, aí sim seria preciso reconstruir à mão.

> ℹ️ **Scripts de uso único** ficam em `app/scripts/` junto com os recorrentes, mas
> não precisam rodar de novo — são o registro do que foi corrigido à mão em produção
> e todos são idempotentes: `corrigir_cnpj_proposta_99`, `corrigir_prox_calibragem`,
> `resgatar_os_sem_caixa`, `importar_servicos_manutencao`, `normalizar_servicos_manutencao`,
> `corrigir_calibracao_de_os_manutencao`, `unificar_markx_mercury`,
> `reverter_posvendas_phoebus_modulo`, `encerrar_caixas_despachadas` (145 caixas / 325 OS
> com card já em Despachado, fechadas em 26/11/2026 com o marcador
> `FINALIZADA PELO TI - FORA DO FLUXO 26/11/26` em `cod_retorno`).
> **Todos simulam por padrão** e só gravam com `--aplicar`.

## Arquitetura

### O ciclo de negócio e o workflow da OS
A Ordem de Serviço avança **linearmente** por fases, cada uma de responsabilidade de uma função. O grafo de transições está centralizado e puro (sem I/O) em [backend/app/core/os_workflow.py](backend/app/core/os_workflow.py):

```
Recebido(4) → Laboratório(5) → Pós-Vendas(6) → Financeiro(10) → Preparando Retorno(7) → Finalizada(8)
```
Com `Cancelada(9)` como saída a qualquer momento.

**A caixa 100% Módulo tem uma segunda rota**, em `PROXIMA_SO_MODULO` (set/2026): o serviço de bancada dela não passa pelo comercial, então a caixa sai do **Laboratório(5) direto para o Financeiro(10)**, pulando Pós-Vendas.

```
Recebido(4) → Laboratório(5) → Financeiro(10) → Preparando Retorno(7) → Finalizada(8)
```

⚠️ **Caixa com Phoebus dentro NÃO pula** — nem o aparelho sozinho, nem o par Phoebus+Módulo. O aparelho gera serviço e precisa do aceite comercial. Isso é **mais estreito** que o critério que bloqueia o card do TaskHS/GrowthHS, e confundir os dois foi o bug de 18/09/2026: 7 caixas de Phoebus+Módulo (1003, 1011, 1028, 1030, 1043, 1047, 1049) foram parar no Financeiro sem aceite, revertidas por `app.scripts.reverter_posvendas_phoebus_modulo`.

**EBS segue as mesmas regras (dez/2026):** o EBS-010 (37) vale como o Phoebus (`fluxo_modulo.hospedeiros()`) e o Módulo para EBS (49) como o Módulo PHOEBUS (`fluxo_modulo.modulos()`). Em toda esta seção, "Phoebus" = `{36, 37}` e "Módulo" = `{47, 49}` — inclusive no inbound do TaskHS (`_tem_phoebus`) e no selo da tela de Ordens.

Quem decide a rota é o chamador, com `fluxo_modulo.caixa_pula_posvendas()` — `all(in modulos())`. **Não confundir com `caixa_de_modulo()`**, que é `any(hospedeiros | modulos)` e responde outra pergunta: "esta caixa vira card no TaskHS/GrowthHS?". As duas respostas não coincidem, e `fluxo_modulo` existe justamente para manter as duas visíveis lado a lado. Ao mexer em transição, lembre que são **dois** mapas: escrever só em `PROXIMA` deixa a rota do módulo para trás em silêncio. `ORDEM_FASES`/`posicao()` **não** mudam — a fase 6 continua na ordem lógica, apenas não é visitada, e é isso que mantém de pé as janelas de nota fiscal e certificado.

⚠️ **Pular a 6 significa ficar SEM `aceite`**: quem grava `aceite`/`data_aceite` é o ramo `origem == 6` do fan-out em `executar_avanco_caixa`, que nessa rota nunca roda. É intencional — aceite é o registro da aprovação comercial, e nesse fluxo não há aprovação a registrar. Não "conserte" marcando aceite automático. Antes do desvio existir, 40 caixas (82 OS) empilharam na fase 6; `app.scripts.mover_phoebus_posvendas` é o acerto delas (39 movidas em 18/09/2026). Esse backfill rodou com o critério largo e levou junto 13 caixas de Phoebus+Módulo que não deviam ter saído — 7 revertidas, 6 já fechadas pelo `ENC-ADM-20260918` e deixadas como estão por já terem sido despachadas.

⚠️ **Caixa 100% Módulo despachada não fecha pelo fluxo normal**: sair da fase 10 exige nota fiscal e sair da 7 exige `cod_retorno`, e essas caixas não têm nem um nem outro. `app.scripts.finalizar_caixas_phoebus` fecha administrativamente, gravando `cod_retorno = 'ENC-ADM-<data>'` como marcador — é por ele que se acha (e se reverte) o lote depois. **Não marca `pago` nem `aceite`**, pelo mesmo motivo do ENC-ADM de 30/07/2026: afirmaria pagamento e aval que o cliente não deu. Em 18/09/2026 fechou 29 caixas / 59 OS (`ENC-ADM-20260918`), poupando as 10 que ainda estavam na empresa (6 delas eram Phoebus+Módulo e hoje o script nem as pegaria).

⚠️ **O ID 10 (Financeiro) é numericamente MAIOR que 7 e 8, mas vem antes deles no fluxo.** Nunca compare fases por ID cru nem escreva a janela como lista literal — use `posicao()`/`ORDEM_FASES` no backend e `posicaoFase()`/`posLaboratorio()` no frontend. Escrever `(5, 6, 7, 8)` para dizer "do laboratório em diante" **omite o Financeiro** e trava a OS lá, sem saída: já aconteceu em 24/08/2026.

As fases são IDs fixos (`FASE_RECEBIDO=4`, `FASE_LABORATORIO=5`, `FASE_FINANCEIRO=10`, `FASE_FINALIZADA=8`); use as constantes e `proxima_fase()`/`eh_ativa()`.

**A OS anda pela CAIXA, não sozinha.** Quem avança de fase é a caixa; a OS acompanha. Por isso a OS nunca pode ficar sem caixa — uma OS solta fica parada para sempre, sem aparecer em caixa nenhuma. Abrir OS sem informar caixa **cria** uma (mesma transação, para não sobrar caixa vazia se a abertura falhar), e tirar a OS de uma caixa é **mover** para outra: desvincular foi removido.

**Cancelar UMA OS é a única saída individual** (`POST /ordens/{id}/cancelar`, só Administrador, motivo obrigatório, só em fase ativa). É para a OS aberta por engano no meio de uma caixa que segue viva: a OS vira fase 9 e **mantém o vínculo com a caixa** — some das contas (`_ordens_ativas`) e do card do TaskHS (`ordens_do_card`), mas o rastro fica. Se sobrar a caixa sem nenhuma OS ativa, ela é arquivada (`fase = None`), igual ao fim de `cancelar_caixa`. Não desfaz calibração já espelhada na frota nem certificado emitido — por isso a fase precisa ser ativa. A tela da caixa esconde as canceladas num bloco recolhido; `/ordens/{id}/avancar` continua 409.

**Reabrir caixa encerrada cria uma caixa NOVA** (`POST /caixas/{id}/reabrir`, Expedição/Administrador, dez/2026): só caixa finalizada (8) ou arquivada (`fase = None`). A nova nasce no Recebido com uma OS por aparelho, herdando só o cadastro (`_HERDA_DA_OS` em [caixas.py](backend/app/api/caixas.py)); calibração, certificado, nota, aceite e pagamento recomeçam. As **fotos** voltam como **cópia** (arquivo novo em `os/{nova_os}` via `storage.copiar_arquivo`, para excluir uma não apagar a outra); registro sem arquivo em disco fica de fora, e se o commit cair os arquivos copiados são apagados. A antiga não muda (só ganha log apontando para a nova). Na caixa cancelada todas as OS estão na 9, e quem separa a OS cancelada **sozinha**, que não volta, é o log `"OS cancelada: ..."` gravado só por `POST /ordens/{id}/cancelar` — mudar esse texto quebra a reabertura. Aparelho com OS ativa em outra caixa → 409, sem criar nada.

**Separar OS em caixa nova mantém a fase** (`POST /caixas/{id}/separar`, Expedição/Administrador, dez/2026): para aparelhos de clientes diferentes que chegaram juntos. Recebe `{ordens: [ids]}` e cria UMA caixa nova com a `data` e a `fase` da original, só nas fases **4, 5, 6** (`core/separar_caixa.py` — do Financeiro em diante nota e pagamento são da caixa inteira). As OS levam tudo (calibração, certificado, fotos, desfecho); a original precisa ficar com ao menos uma OS ativa. ⚠️ **No Pós-Vendas recusa deixar qualquer das duas caixas 100% Módulo** (`caixa_pula_posvendas`): `PROXIMA_SO_MODULO` não tem a 6, e a caixa ficaria sem saída. O principal de cada lado sai de `principal_apos` (mantém o da original se ele ainda tem OS ali, senão o cliente único, senão `None`) — nunca um principal que saiu da caixa. Reespelha o TaskHS das duas e, se já saiu do Laboratório, cria o card do GrowthHS da nova. ⚠️ **O card da ORIGINAL no GrowthHS não perde os aparelhos** — o CRM é create-or-return por `external_id` e não atualiza card existente; a tela avisa para tirar à mão.

**Concluir o laboratório exige o certificado do tipo de serviço da OS** (`C` → certificado de calibração, `M` → relatório de manutenção, `A` → os dois). Os desfechos `liberado` e `sem_conserto` saem sem documento — é para isso que existem.

Ao concluir o laboratório, os dados de calibração são **espelhados** no registro da frota do cliente (`equipamento_cliente`/`historico_equipamento`).

⚠️ **O espelhamento é só para OS que TÊM calibração** (`"C" in tipos_para(ordem)` — tipos `C`, `A` e o legado sem tipo). Numa OS só de manutenção (`M`) ele renovava `ult_calibragem`/`prox_calibragem` com a data da manutenção: a próxima calibração era empurrada e a garantia que mudava era a de **calibração**, não a de manutenção — 6 aparelhos afetados até 03/09/2026 (OS 11166 / caixa 997). A **garantia de manutenção** é derivada em `_ultima_manutencao` ([ordens.py](backend/app/api/ordens.py)) e vale desde `desfecho_lab == concluido`, simétrica à de calibração; a data base é `manutencoes.data_manutencao` (a data real do serviço), com a da OS como fallback.

### Autorização
[backend/app/api/deps.py](backend/app/api/deps.py) define a autorização. O JWT carrega `tipo` (só `usuario`; token de `cliente` é recusado desde a remoção do portal) e `token_use` (`access`/`refresh`):
- `get_current_usuario` — autentica a equipe interna. Não há mais `get_current_cliente`; o acesso de fora é só a consulta pública, sem token.
- `require_funcao("Administrador", "Expedição", ...)` — gateia escrita por função interna. Os nomes das funções são strings em PT-BR (ex.: `"Comercial Pós-Vendas"`).

**Token de agente do HS.OS (Guardi), nov/2026.** Bearer com `iss == "hsos"` desvia em `get_current_usuario` para [core/agente.py](backend/app/core/agente.py): **EdDSA via PyJWT** (o `python-jose` do login não verifica EdDSA), `aud == "gestorhs"`, `exp` a no máximo 600 s, usuário pelo **e-mail exato** do `sub` e ativo — entra como a pessoa, com a função dela; `act.sub` (o bot) vai para `request.state.agente`. Chave em `HSOS_AGENTE_CHAVE_PUBLICA` (vazia = todo token de agente leva 401). ⚠️ **É allowlist**: `GET` das rotas de `ROTAS_AGENTE` (com `/auth/me`) e, desde a fase 2a (12/11/2026), as três escritas de `ESCRITAS_AGENTE` — `POST /ordens`, `POST /caixas/{caixa_id}/avancar`, `POST /equipamentos-cliente` —, onde vale o `require_funcao`/`exige_funcao_da_fase` da rota com a função do dono (e a trava da Consulta). Qualquer outra, inclusive GET, dá 403. A fase 2b (12/11/2026) somou `POST /ordens/{ordem_id}/gerar-certificado` (e o GET de `certificado-campos`): ⚠️ **pelo agente, gerar NÃO toca em `cert_overrides`** — ignora os campos de override do corpo e preserva o gravado (pela tela, corpo sem override zera). Também só na **fase 5** (fora dela, 409; regerar OS antiga é pela tela) e grava só os `calib_*` que vieram no corpo (`model_fields_set`) — a tela continua gravando o conjunto inteiro. `desfecho-lab` segue fechado ao agente. A fase 2c (12/11/2026) somou `POST /propostas` e `PUT /propostas/{proposta_id}` (e os GETs `/propostas/padrao`, `/servicos`, `/produtos`), valendo o `_escrever`: ⚠️ pelo agente o `destinatario` só **vincula** — `DestinatarioVinculoIn` (`{tipo, id}`, `extra="forbid"`) via `ps.vinculo_do_cadastro`, como o duplicar; bloco com dados ou `nova_empresa` → 403, e a tela recebe 422 se mandar só `{tipo, id}`. No `PUT`, `destinatario` → 403 e proposta faturada → 409; `alterado_por` leva `via <bot>`. Nada agenda o Tiny a partir do agente. Pelo agente, `sem_nota_fiscal = true` é 403 mesmo para Administrador, e `registrar_log` acrescenta `via <bot>` (lido de `usuario.via_agente`, atributo transitório que o caminho de login normal zera). Rota nova só chega ao Guardi entrando **nos dois** catálogos (aqui e no HS.OS). **`GET /agente/capacidades`** (13/11/2026, só token de agente — login normal 404) devolve `{papel, rotas}` com os pares do allowlist que o login do dono usa, para a tela "Capacidade" do HS.OS. As funções de cada escrita estão declaradas em `FUNCOES_DAS_ESCRITAS` (de onde sai `ESCRITAS_AGENTE`); `/caixas/{id}/avancar` é `POR_FASE` (entra se a função responde por alguma fase com saída). ⚠️ Mudou um `require_funcao` dessas rotas? Atualize a tabela — `test_agente_capacidades.py` percorre o allowlist função a função contra a rota de verdade e cai se divergir. A varredura em `test_funcao_consulta.py` recusa o agente em toda rota fora da allowlist. As leituras de certificado (da OS e do aparelho) e de proposta trazem `link_pdf` — o mesmo link público dos cards do TaskHS, para todo usuário — e, só para o agente, `GET /ordens/{id}/certificados` sai **sem o `html`** (`eh_agente(request)`).

No frontend, o espelho dessas regras está em [frontend/src/auth/roles.ts](frontend/src/auth/roles.ts) (`podeAbrirOS`, etc.) — ao adicionar uma regra de função, atualize **os dois lados**.

### Certificados (área mais ativa do código)
A geração de certificado é o subsistema mais elaborado:
- [backend/app/core/certificado_gerar.py](backend/app/core/certificado_gerar.py) — motor que monta o contexto a partir da OS e substitui tokens `[campo]` no HTML do modelo. A lista `CAMPOS` define os tokens suportados (nomes batem com o legado, com aliases amigáveis).
- **Overrides por OS**: a coluna `ordens.cert_overrides` (JSON, migração `0008`) guarda ajustes de campos válidos só para aquela OS. `montar_contexto` sobrepõe esses overrides sem alterar o cadastro do cliente/aparelho. O endpoint `certificado-campos` ([certificados_os.py](backend/app/api/certificados_os.py)) entrega os campos pré-preenchidos e editáveis; o modal do frontend grava os overrides ao gerar/regerar.
- Certificado pode ser gerado em **qualquer OS pós-laboratório (fases 5–8)**, inclusive sob demanda em OS antigas.
- [certificado_pdf.py](backend/app/core/certificado_pdf.py) gera o PDF; [storage.py](backend/app/core/storage.py) lida com upload de imagens/PDF (limite 10 MB; `UPLOAD_DIR` em config).

⚠️ **O token `[modelo]` vem de `equipamentos.descricao`** (`modelo_marca()`), mas **os modelos de certificado de calibração trazem o modelo FIXO no HTML** — nenhum deles usa o token. Só o modelo único de **manutenção** usa `[modelo]`, então renomear um equipamento do catálogo muda o relatório de manutenção e **não** o certificado de calibração. Foi o que permitiu unificar em set/2026 os cadastros duplicados de **Mark-X** (ids 3 + 1) e **Mercury** (ids 4 + 29) — duplicados só pela impressora, distinção que o certificado não faz. Sobraram os ids **3 (`Mark-X`)** e **4 (`Mercury`)**; `unificar_markx_mercury` fez a migração e recusa o par se os modelos divergirem.

⚠️ **Quatro FKs referenciam `equipamentos.id`**: `equipamentos_cliente`, `certificados` e as **legadas `documentos` e `links`** (sem model aqui — nada no GestorHS as lê, mas a FK existe). Apagar um cadastro sem tratar as quatro morre em `documentos_equipamento_fkey`. Levante FK sempre por **`pg_constraint`**: uma consulta ao `information_schema` juntando `constraint_column_usage` devolve vazio e dá a falsa impressão de que não há FK nenhuma.

`status_calibracao()` em [calibracao.py](backend/app/core/calibracao.py) classifica a próxima calibração (`sem_data`/`vencido`/`vencendo`/`em_dia`, janela padrão 90 dias) — reutilize-o em vez de recalcular.

### Relatório de Manutenção
Documento irmão do certificado de calibração, gerado pelo **mesmo motor** (modelo HTML no banco com tokens `[campo]` + Playwright). O que muda:

- **Modelo ÚNICO para todos os aparelhos** — os relatórios só diferem em marca, modelo e série, que são dados. Vive em `certificados` com `equipamento` **nulo**, e `modelo_para()` cai nele quando não há modelo do aparelho. ⚠️ **Esse fallback vale só para o tipo `M`**: existe um registro tipo `C` com `equipamento` nulo (o "legado" de julho) que não pode virar padrão de calibração. As rotas por aparelho recusam `tipo=M`.
- **A fonte do modelo é versionada** em `docs/certificado-manutencao/modelo-relatorio-manutencao.html`. Editar lá e publicar com `python -m app.scripts.publicar_modelo_manutencao --aplicar` (mostra o diff antes) — colar à mão na tela fazia as duas versões divergirem em silêncio.
- **O registro da manutenção** fica em `manutencoes` (uma por OS, espelhando a unicidade de `os_certificados`), com N serviços de um **catálogo fechado** (`manutencao_servicos`, com `codigo` que amarra ao catálogo comercial `servicos`). Núcleo puro em [app/core/manutencao.py](backend/app/core/manutencao.py).
- **O resumo é composto**, não digitado: aparelho e frase de conformidade uma vez, serviços listados. A composição tem dono no **servidor** (`compor_resumo`); o modal só faz preview, com um espelho em `frontend/src/app/ordens/manutencao.ts` — mexer num, mexer no outro.
- **O resumo editado à mão fica congelado.** O modal guarda a última composição automática e só recompõe enquanto o texto for igual a ela. Ao reabrir, `composicao` é **recalculada a partir dos serviços salvos**, nunca copiada do texto salvo — copiar fazia o texto do técnico ser sobrescrito ao marcar qualquer serviço.
- Gerar sem manutenção registrada é recusado com 409: documento em branco não deve sair.

### Nota fiscal: N por CAIXA, colunas antigas congeladas
A nota fiscal foi de **uma por OS** (três colunas em `ordens`) para **N por CAIXA** (tabela `notas_fiscais`, migração `0029`) em set/2026 — o Financeiro precisa anexar, além da nota do serviço, a de remessa do envio.

- **Anexar é em lote e ACUMULA.** `POST /caixas/{id}/notas-fiscais` recebe três **listas paralelas** (`numeros`, `arquivos_pdf`, `arquivos_xml`) e grava tudo-ou-nada: se um arquivo do lote for inválido, os já gravados são apagados do disco antes do erro subir. O comportamento antigo *substituía* a nota anterior; o novo acrescenta.
- **Anexar e remover valem nas fases 10 e 7** (`FASES_NOTA` em [notas_fiscais.py](backend/app/api/notas_fiscais.py)) — é a janela em que o Financeiro ainda corrige a nota errada. Lista explícita, nunca `fase >= 7`.
- ⚠️ **As colunas `ordens.nota_fiscal`, `nota_fiscal_xml` e `nota_fiscal_numero` estão CONGELADAS**: existem, mas nenhum caminho novo escreve nelas. Servem só para manter de pé `GET /ordens/{id}/nota-fiscal` e o link público `nf:{ordem_id}`, cujos links já estão publicados em cards do TaskHS. **Não volte a escrever nelas** — dual-write criaria duas fontes de verdade para o mesmo dado.
- **O subdir depende da origem da nota.** `nota_fiscal.subdir_nota(ordem_id, caixa_id)`: nota criada pela tela vive em `notas-fiscais/caixa/{caixa_id}`; nota vinda do backfill tem `ordem` preenchido e aponta para `notas-fiscais/{ordem_id}`, onde o arquivo já estava. A `0029` **não move arquivo nenhum**.
- ⚠️ **`NotaFiscal.ordem` e `Ordem.notas_fiscais` são nomes simétricos com sentidos OPOSTOS**: o primeiro é "os arquivos desta nota ficaram no subdir daquela OS" (marca do backfill); o segundo é "as notas da minha caixa".
- **O guard de avanço aceita DUAS fontes** (`_tem_nota_fiscal` em [caixas.py](backend/app/api/caixas.py)): linha em `notas_fiscais` **ou** coluna legada em alguma OS ativa. O segundo termo existe para caixa antiga com PDF sem XML, que ficou fora do backfill (`arquivo_xml` é NOT NULL). A semântica é **"alguma OS tem nota"**, não "todas" — mudou em set/2026 e tem teste próprio.
- **Link público por nota** é `nf:n:{nota_id}` ([nota_fiscal_link.py](backend/app/core/nota_fiscal_link.py)), com prefixo próprio para não colidir com o `nf:{ordem_id}`, que **não pode mudar**. PDF e XML assinam mensagens distintas.
- **A obs4 do card do TaskHS** tem uma linha por nota (`NF <numero> — PDF: ... · XML: ...`) e cai no formato legado quando a caixa não tem linha na tabela. O único teste que percorre a corrente inteira (HTTP → `agendar_espelhamento_caixa` → `_montar_payload_caixa` → obs4) é `test_anexar_nota_fiscal_reagenda_card`; os demais chamam `montar_obs_caixa` direto e **não pegariam** um `notas=notas` esquecido na chamada.

### Padrão da proposta
O texto padrão da proposta nova (observação, validade, frete por região, UF → região e os dois blocos de "Outros itens", padrão e Phoebus) vive **só no servidor**, em [app/core/proposta_padrao.py](backend/app/core/proposta_padrao.py), servido por `GET /propostas/padrao?modelos=&series=` — a tela e o Guardi leem dali (o antigo `propostaDefaults.ts` saiu em nov/2026). O HTML tem que sair igual ao que a tela gerava: `tests/fixtures/proposta_padrao_ts.json` foi gerada do TS original e `test_proposta_padrao.py` compara byte a byte. Mudou o texto? Atualize a fixture junto, de propósito.

### Exportação para Excel
A exportação para Excel tem o motor puro em [backend/app/core/planilha.py](backend/app/core/planilha.py) (formatação do xlsx, sem domínio) e as colunas de cada planilha em [backend/app/core/exportacoes.py](backend/app/core/exportacoes.py). Cada endpoint `GET .../exportar` reaproveita o mesmo helper `_query_*` da listagem correspondente — é o que impede a planilha de divergir da tela. No frontend, o componente compartilhado é [frontend/src/components/ui/BotaoExportar.tsx](frontend/src/components/ui/BotaoExportar.tsx).

### Empresas e destinatário da proposta
**Empresa** é uma filial: só dados cadastrais, com matriz **opcional** em `empresas.cliente` — os aparelhos da proposta vêm da frota da matriz. A proposta tem como destinatário um Cliente (`propostas.cliente`) **ou** uma Empresa (`propostas.empresa`, e aí `cliente` é a matriz dela).

- **Não existe mais "dados só nesta proposta".** O modal manda um bloco `destinatario` e o servidor, na mesma transação, grava no cadastro de origem (ou cria a Empresa), acerta as FKs, valida os aparelhos contra a frota e congela a cópia. Núcleo puro em [app/core/empresa.py](backend/app/core/empresa.py).
- ⚠️ **`propostas.destinatario` é a cópia congelada e só o servidor escreve.** Ela só é (re)escrita quando o payload traz `destinatario` — `PUT` sem ele não mexe na cópia (o modal sempre manda). **Duplicar** grava na nova proposta o destinatário atual da original (a cópia, ou o legado), sem recongelar do cadastro. O PDF lê dela; proposta antiga ainda sem cópia cai em `destinatario_legado` (cadastro + override), que reproduz o PDF de antes.
- ⚠️ **O bloco `destinatario` SUBSTITUI o cadastro inteiro, inclusive a matriz.** O campo "Cliente matriz" é editável no modal da proposta tanto em `nova_empresa` quanto numa Empresa **já cadastrada** (set/2026) — é de lá que vem a frota, e filial sem matriz não aceita aparelho, então resolver isso exigia sair da proposta. Consequência: `matriz` ausente no payload **desvincula** a filial (`empresas.cliente = NULL`), igual a nome ou e-mail em branco. Trocar a matriz move `propostas.cliente` junto e o frontend limpa os aparelhos marcados, que eram de outra frota. A **inscrição estadual** continua só na página Empresas.
- ⚠️ **`propostas.cliente_override` está CONGELADA**, como as colunas legadas de nota fiscal: nenhum caminho novo escreve nela.
- **Documento único somando `clientes` e `empresas`** (`checar_documento_livre`); do lado de Clientes a trava só olha Empresas.
- **Empresa que passou a ter frota vira Cliente** (`POST /empresas/{id}/transformar-em-cliente`, só Administrador, dez/2026; `empresa_servico.transformar_em_cliente`): cria o Cliente com o mesmo documento e dados (herda o `tiny_id` — mesmo contato) e **apaga** a Empresa. Propostas destinadas a ela ficam com `empresa = NULL` e `cliente` = a matriz (os aparelhos são da frota dela; sem matriz, o cliente novo); as faturadas por ela passam para `faturar_cliente` = o novo. As cópias congeladas não mudam. ⚠️ `clientes.numero` é inteiro e `empresas.numero` texto: o que não for só dígito vai para o início do complemento.
- **Documento de cadastro existente não muda pela proposta** — o servidor ignora; corrige-se na página de Clientes/Empresas.
- Procedimento de produção em [docs/operacao-empresas-migracao.md](docs/operacao-empresas-migracao.md).
- **Faturamento em outro CNPJ (dez/2026, migração `0035`):** a proposta pode ser faturada por um Cliente ou Empresa diferente do destinatário (`propostas.faturar_cliente`/`faturar_empresa`, FKs `SET NULL`, mais a cópia congelada `propostas.faturamento`, só o servidor escreve). Payload `faturamento: {tipo, id}`.
  - ⚠️ **No `PUT`, ausente ≠ `null`:** ausente não mexe; `null` remove; `{tipo, id}` vincula e recongela. Igual ao destinatário → 422. Vínculo **igual** cujo cadastro foi inativado depois mantém a cópia (sem 409). `Duplicar` copia FKs + cópia sem recongelar.
  - A cópia inclui `inscricao_estadual`, que a do destinatário **não** tem. `Proposta.cliente_rel`/`empresa_rel` agora exigem `foreign_keys=` explícito (duas FKs para cada tabela).
  - **O PDF** ganha a coluna "Faturamento" e uma frase explicativa; sem faturamento o HTML sai byte a byte igual (`tests/fixtures/proposta_pdf_sem_faturamento.json`).
  - **Tiny:** cadastro de faturamento sem `tiny_id` e com status ≠ `erro` vira `pendente` e sincroniza (só pela tela; o agente do Guardi pode mandar o campo, sem Tiny).
  - **TaskHS:** a obs4 abre com `FATURAR EM: {nome} — CNPJ/CPF {doc}`. Mudou o faturamento → reespelha só as caixas com `numero_proposta == proposta.numero` **só na fase 10** (na 6 a obs4 ainda não aparece e o sync arrastaria cards movidos à mão; nas 7/8 também arrastaria de volta).
  - ⚠️ **As regras de `faturar`/`conferir()`/inbound do GrowthHS NÃO mudaram.** A tela da caixa só avisa (bloco âmbar + modal de confirmação em "Marcar como Faturada").
  - Modal: órfão (FK nula, cópia mantida) mostra aviso; na edição, órfão intocado omite o campo; em criar/duplicar, bloqueia salvar até escolher outro ou desligar.
- **Espelhamento no Tiny ERP (API v2):** Empresa criada ou editada vira contato no Tiny, em segundo plano e best-effort ([core/tiny.py](backend/app/core/tiny.py) puro + [integrations/tiny_client.py](backend/app/integrations/tiny_client.py)). Nasce desligada: sem `TINY_TOKEN` é no-op. O estado fica em `empresas.tiny_id/tiny_status/tiny_erro/tiny_em` e aparece na página Empresas, com botão de reenviar.
- ⚠️ **`contato.alterar.php` APAGA o que não for enviado** e **`tipos_contato` ACUMULA**: a edição lê o contato (`contato.obter.php`) e reenvia inteiro, preservando código, tipos, fantasia, pessoas de contato e e-mail de NFe. "Não encontrado" na pesquisa é o **erro 20**, não lista vazia.
- **Empresa parada em `pendente` é reenviada sozinha:** `app/tarefas/tiny_pendentes.py` cria uma task de fundo no lifespan que varre a cada **10 min** (`JOB_TINY_INTERVALO_MIN`) as Empresas ativas com `tiny_status = 'pendente'`, até **20 por volta** (`JOB_TINY_LIMITE`), 7s entre elas — cada empresa gasta 2 das 20 chamadas/minuto da conta. Sem pendência, sai sem falar com o Tiny. Nasce DESLIGADO: ligue com `JOB_TINY_ATIVO=true`, e ele também não sobe sem `TINY_TOKEN`. ⚠️ **Só `pendente`** — `erro` é recusa que não muda sozinha (repetir gastaria chamada para sempre) e `tiny_status` nulo é cadastro anterior à integração, que continua sendo do script de carga.
- ⚠️ **A trava do sync é `FOR UPDATE OF empresas`, não `FOR UPDATE` cru.** `Empresa.matriz_rel` é `lazy="joined"`, então toda leitura de Empresa sai com `LEFT OUTER JOIN clientes` e o Postgres recusa (`FOR UPDATE cannot be applied to the nullable side of an outer join`). Isso derrubou **todo** espelhamento em tempo real de 16 a 17/09/2026 — criar, editar e o botão Reenviar — e o `except` best-effort engolia a falha, deixando a empresa em `pendente` para sempre (indistinguível de "na fila" na tela). **O SQLite ignora `FOR UPDATE`, então nenhum teste de comportamento pega**: o teste é `stmt_travar_empresa` compilada no dialeto do Postgres (`test_tiny_client.py`).
- ⚠️ **O Tiny não tem ambiente de teste** e o token vale para a empresa toda: teste automatizado nunca chama a API (tudo com `httpx` mockado). Procedimento em [docs/operacao-tiny-empresas.md](docs/operacao-tiny-empresas.md).
- **Cliente destinatário de proposta também vai para o Tiny** (set/2026), mas **só é criado ou adotado, nunca alterado** — o cadastro do legado tende a ser pior que o de lá. Criar, editar ou **duplicar** proposta para Cliente sem `tiny_id` marca `clientes.tiny_status = 'pendente'` e agenda `sincronizar_cliente`; com `tiny_id`, nenhuma chamada. **Cliente inativo entra** (teve proposta, pode ser faturado). Só o destinatário conta: proposta para Empresa não leva a matriz. O worker de reenvio atende Empresas primeiro e divide o mesmo teto com os Clientes. A carga dos antigos é `app.scripts.enviar_clientes_tiny`. O cliente 692 (IMETAME) foi criado à mão em 22/09/2026 (contato 610662219) e é adotado pela carga.

### Integracao com o TaskHS
A cada abrir/avancar/cancelar, o GestorHS espelha a **CAIXA** como um card no board `Servico` do TaskHS ([app/core/taskhs.py](backend/app/core/taskhs.py) puro + [app/integrations/taskhs_client.py](backend/app/integrations/taskhs_client.py) I/O, disparado via `BackgroundTasks` best-effort). Nasce desligada: sem `TASKHS_BASE_URL`/`TASKHS_API_KEY` eh no-op. Correcao de drift: `python -m app.scripts.sincronizar_taskhs_caixas --caixas 745,749`.

⚠️ **Um card por CAIXA, nunca por OS** — nas duas integracoes (TaskHS e GrowthHS). Os aparelhos da caixa entram como linhas das obs (TaskHS) ou itens de `devices[]` (GrowthHS); a OS **nao** vira card sozinha. Espelhar uma OS abre um SEGUNDO card para a mesma caixa e a expedicao passa a ver a mesma caixa duas vezes no board — aconteceu de jul a set/2026 pela rota `PATCH /ordens/{id}/tipo-servico`, que sobrou espelhando por OS depois da migracao para caixa (28 cards orfaos no board). O caminho por OS foi removido inteiro em set/2026 (`agendar_espelhamento`, `montar_payload`, `montar_card_os`, `sincronizar_taskhs`, `reenviar_os_taskhs`). Rota nova que precise atualizar o card busca a caixa da OS e chama `agendar_espelhamento_caixa`. Cuidado extra ao ressuscitar qualquer coisa por OS: o `external_id` do card e' o id da caixa no MESMO namespace de `source`, entao um card por OS pode sobrescrever o card de uma caixa de id igual, em silencio.

⚠️ **Só a caixa 100% Módulo fica fora do board do TaskHS** (`fluxo_modulo.caixa_so_de_modulo`, `all(in modulos())`). Caixa com Phoebus dentro — sozinho, com o módulo dele, ou junto de aparelho comum — **vira card**: ela passa por serviço, e o card é o elo que o inbound usa para achar a caixa. Mudou em 18/09/2026; antes o critério era `caixa_de_modulo` (`any`), largo demais, e o setor de Serviços criava esses cards à mão (12 deles, dos quais 8 foram adotados — ver [docs/operacao-taskhs-adocao-cards.md](docs/operacao-taskhs-adocao-cards.md)).

⚠️ **O board do GrowthHS mantém o critério LARGO** (`caixa_de_modulo`, `any`), e a divergência é intencional: aquele board é comercial e Phoebus não tem proposta nele. Ao mexer num, não "uniformize" o outro.

O card leva as seis obs por etapa (cabecalho + aparelhos, Laboratorio, Pos-Vendas, Financeiro, Preparando Retorno, Finalizada) e, na secao de Laboratorio, um link publico de download do certificado (`/publico/certificado/...`, token HMAC sem login, via `app/core/certificado_link.py` e `app/api/publico.py`; base em `CERT_PUBLIC_BASE_URL`).

⚠️ **As obs SO tem a porta da integracao.** O `PATCH` de card do TaskHS
(`CardUpdate`) nao expoe `obs1..obs6` — nenhuma tela edita aquele texto. Consertar uma
obs errada e' refazer o upsert. Mas `sincronizar_taskhs_caixas` manda o card para a lista
da **fase atual**, e o board tem listas DEPOIS da 7 (`209` Preparando para Envio, `210`
Correios) para onde a expedicao move a mao — o GestorHS nunca sai da 7. Num card ja
despachado, sincronizar pela fase o **arrasta de volta** e desfaz o trabalho da
expedicao: passe `--lista <id atual do card>` (uma caixa por vez) para atualizar so as
obs. Confira o `list_id` do card antes.

⚠️ **`caixas.numero_proposta` nao e' conferido por ninguem.** O numero vem de
`business_info.proposal_number` do card do GrowthHS — **campo de texto livre digitado a
mao** — e o inbound `/integracao/growthhs/caixas/{id}/ganho` grava sem checar o cliente.
A tela da caixa (`PropostaCaixaCard`) entao oferece "Marcar como Faturada" em cima do que
aquele numero resolver. Em 17/09/2026 isso fez o Financeiro faturar a proposta 232
(Maringa Ferro-Liga) pela caixa 979 (Univale). Corrigir com
`app.scripts.corrigir_proposta_caixa`, que tem em `conferir()`/`clientes_da_caixa()` a
regra que **ainda falta no inbound**.

**A troca do numero tem duas portas e um miolo** (`aplicar_troca_proposta` em
[caixas.py](backend/app/api/caixas.py)): a tela (`PUT /caixas/{id}/proposta`) e o CRM
(`PUT /integracao/growthhs/caixas/{id}/proposta`, mesma API key do Ganho, nov/2026). O CRM
chama **antes** de gravar o numero no card e so grava se o GestorHS aceitar — o `detail`
das recusas (404/409/422) vira o toast do usuario la, entao as mensagens de `conferir()`
citam clientes pelo **nome** e precisam continuar legiveis. Numero igual devolve
`alterada: false` sem gravar nem reespelhar. O Ganho continua gravando sem conferir.

**Inbound: o card no Financeiro avança a caixa.** `POST /integracao/taskhs/caixas/{id}/financeiro` ([integracao_taskhs.py](backend/app/api/integracao_taskhs.py)) move a caixa de Pós-Vendas(6) para Financeiro(10), disparado pela automação do TaskHS quando o card entra na lista **205**. Existe porque a caixa com Phoebus não tem proposta no GrowthHS, logo não tem o gatilho de "Ganho". Chave **própria** (`TASKHS_INBOUND_API_KEY`), vazia = 503.

- ⚠️ **Recusa 409 caixa sem Phoebus.** A trava é positiva (`_tem_phoebus`), não `not caixa_so_de_modulo(...)` — a negação deixaria passar a caixa **normal**, e sair da fase 6 grava `aceite`/`data_aceite`. Na caixa normal esse aval vem do "Ganho" no GrowthHS; deixar o TaskHS gravá-lo forjaria aprovação comercial.
- ⚠️ **Caixa arquivada (`fase is None`) é recusada ANTES da trava de Phoebus**, com a mensagem de fase errada (`"caixa nao esta em Pos-Vendas"`) e não a de Phoebus — senão `_ordens_ativas` devolveria lista vazia e a trava de escopo responderia "sem Phoebus" para uma caixa que na verdade foi cancelada, mensagem enganosa. Os demais casos de fase errada (ex.: caixa em Laboratório) passam pela trava de Phoebus primeiro.
- **O laço card → caixa → card se fecha sozinho:** avançar a caixa move o card para a 205, o que dispara a automação de volta. Não é loop porque a regra em [core/avanco_inbound.py](backend/app/core/avanco_inbound.py) devolve `no_op` para caixa já na 10 e o endpoint responde `movida: false`.
- A regra "essa caixa pode avançar agora?" é **compartilhada** com o inbound do GrowthHS (`core/avanco_inbound.py`). Ao mexer, lembre que são dois chamadores.
- O lado TaskHS (a ação `avisar_gestorhs` no motor de automação) vive no **outro repo**; a especificação dos dois lados está em [docs/superpowers/specs/2026-09-18-taskhs-inbound-financeiro-design.md](docs/superpowers/specs/2026-09-18-taskhs-inbound-financeiro-design.md).

### Histórico do cadastro (Cliente e Empresa)
Toda criação, alteração e exclusão de `Cliente`/`Empresa` vira uma linha em `cadastro_historico` (aba Histórico na tela), **sem ninguém precisar lembrar**: o gancho de sessão em [models/historico_eventos.py](backend/app/models/historico_eventos.py) é registrado na classe `Session` e vale para API, scripts e testes. O núcleo puro (campos, normalização, diff) está em [core/historico_cadastro.py](backend/app/core/historico_cadastro.py).

- **Uma linha por cadastro por TRANSAÇÃO**, não por flush: o `before_flush` acumula o diff em `session.info` e o `before_commit` grava. `tiny_*`, `created_at` e `updated_at` são ignorados (o worker do Tiny mexe neles a cada 10 min). Valor em branco e `None` são o mesmo valor.
- ⚠️ **SQL cru escapa do gancho** (`update()`/`delete()` em massa, `text()`, `db.execute`): sem objeto no ORM não há diff. Script que altere cadastro por SQL não deixa histórico — altere pelo ORM, ou mantenha o SQL e registre a linha com `enfileirar_manual`. Caso conhecido: o SQL cru do `unificar_clientes` muda a matriz das filiais (`empresas.cliente`, inclusive o `SET NULL` do DELETE do absorvido) **sem** linha no histórico da Empresa.
- ⚠️ **Não é best-effort**: a gravação roda dentro do commit, então se falhar a transação inteira cai. Por isso a `0034` tem de estar em produção ANTES do deploy — sem a tabela, todo commit que toque em Cliente/Empresa estoura.
- **Rota que escreve cadastro declara a origem** com `definir_contexto(db, usuario, "origem")` (`definir_origem` troca só a origem). Sem declarar, a linha sai como `desconhecida`. O contexto sobrevive ao commit, então cada rota redeclara a sua. Pelo agente do HS.OS o nome leva `via <bot>`.
- **`cadastro_id` é SEM FK de propósito:** o histórico sobrevive à exclusão e à unificação do cadastro.
- **`unificar_clientes` leva o histórico do absorvido** (`marcar_unificacao`): reaponta as linhas para o sobrevivente, suprime o `excluido` do absorvido (`suprimir_exclusao`) e grava um `unificado` com o cadastro absorvido como `[valor, None]`. As linhas que chegam (e o próprio `unificado`) levam `absorvido_de = <id do absorvido>` — o `coalesce` preserva o valor de uma unificação anterior (cadeia). É por ele que a tela reconstrói o endereço do absorvido numa trilha separada (`enderecosPorRegistro`): misturar as duas trilhas contaminava o endereço do sobrevivente.
- ⚠️ As colunas monitoradas usam `active_history=True`: após o commit os atributos expiram e `load_history()` não recupera o "antes" de um atributo expirado — sem isso o valor anterior se perderia em silêncio. Não remova.
- ⚠️ Rollback de **savepoint** não limpa os pendentes da transação externa (só o rollback da transação de fora limpa): um `begin_nested()` desfeito ainda deixa o diff dele acumulado.
- **Liberar** um savepoint também dispara `before_commit`; o gancho sai sem gravar quando `session.in_nested_transaction()` e só o commit de fora grava. Efeito colateral do item acima: um Cliente **criado** dentro de savepoint depois desfeito ainda gera `criado` (hoje não há `begin_nested` no código, então não acontece).
- `origem` e `usuario_nome` são `String(255)` e o gancho trunca em 255 (`LIMITE_TEXTO`): a origem do `unificado` leva o nome do absorvido e estourava no Postgres.

### Consulta pública de certificados
Página `/consulta`, `/consulta/cnpj/:cnpj` e `/consulta/serie/:serie` ([src/consulta/](frontend/src/consulta/)), sem login, sobre `GET /publico/consulta/cnpj/{cnpj:path}`, `/serie/{serie:path}` e `/gerais` ([consulta_publica.py](backend/app/api/consulta_publica.py); regra pura em [core/consulta_publica.py](backend/app/core/consulta_publica.py)). A tela do cliente tem o botão "Link da consulta", que copia o link. Datas saem em `America/Sao_Paulo`. Sem migração: as tabelas `usuarios_cliente` e `solicitacoes` (e os models) ficaram, sem uso.

- ⚠️ **Só aparece certificado de OS nas fases {6, 10, 7, 8}** — allowlist explícita, nega por padrão (`None`, 4, 5 e 9 ficam de fora). Nunca escreva como `fase >= x`: o ID 10 quebra a comparação.
- **Fontes:** `os_certificados` (C/M); o PDF enviado (`ordens.pdf_certificado`) e o HTML legado (`ordens.certificado`) **só quando a OS não tem `os_certificados` tipo C**; e `certificados_venda`. Links assinados novos: `cv:{id}`, `certpdf:{ordem_id}`, `certleg:{ordem_id}` (rotas `/publico/certificado-venda`, `/certificado-pdf`, `/certificado-legado`).
- ⚠️ **Dono com CPF e sem CNPJ: lista os certificados sem `url`** (sem download). A busca por série não devolve nome, documento nem patrimônio do dono.
- ⚠️ **Limite por IP** ([core/limite_ip.py](backend/app/core/limite_ip.py)): 30 buscas por 10 min (`CONSULTA_LIMITE`/`CONSULTA_JANELA_MIN`), em memória e por processo; `/gerais` não conta. O `X-Forwarded-For` só vale quando o par direto é privado/loopback (o Traefik na rede do Docker) e, nesse caso, usa-se a **última** entrada — a primeira é forjável. IPv6 agrupa por /64; LRU de 10 mil IPs.
- **Certificado legado sai no VISUAL DO ATUAL com o texto antigo** (`certificado_legado.renderizar`, dez/2026, a pedido da Qualidade): `certificado_legado_layout.extrair` lê o esqueleto do HTML do CKEditor em blocos (sem reescrever frase) e `montar` gera o mesmo layout dos modelos EPS-LAB (cabeçalho em tabela com o código e título do **modelo atual do aparelho** via `cabecalho_do_modelo`, seções 1–9, duas páginas), renderizado pelo `html_para_pdf` comum. ⚠️ **O texto fixo do modelo atual NÃO entra** (técnico, método, padrão, "APROVADO", garantia, selos ISO, revisão): afirmaria o que o antigo não disse. Campo sem dado fica vazio; o texto antigo vai para a seção equivalente. Validado nos 10.307 de produção: todos lidos e nenhuma palavra do original perdida. Não leu → cai no formato antigo (`preparar_html`). Valor torto do original (ex.: `01/01/1`) sai como está.
- ⚠️ **O HTML legado apontava a assinatura para o site antigo (404).** [certificado_legado.py](backend/app/core/certificado_legado.py) troca a URL por `ASSINATURA_LEGADO_DATA_URI` ou remove o `<img>` se vazia. **Pendente:** o arquivo original da assinatura vir do Erick/Qualidade.

### Cliente de API do frontend
[frontend/src/lib/api.ts](frontend/src/lib/api.ts) centraliza todo o acesso HTTP:
- **Refresh single-flight**: renova o token automaticamente no 401, com uma única promise compartilhada (`refreshOnce`) para evitar múltiplos refreshes concorrentes.
- **URL da API em camadas**: `window.__API_URL__` (injetado em runtime via `/config.js` em produção, sem rebuild) → `VITE_API_URL` (build) → `http://localhost:8000`.

### Convenções de estrutura
- **Backend**: um arquivo por modelo em `models/`, schemas Pydantic em `schemas/`, routers em `api/` (registrados manualmente em [main.py](backend/app/main.py) — ao criar um router novo, adicione o `include_router`). Lógica de negócio pura vai em `core/` (sem I/O, testável isolada).
- **Frontend**: módulos por domínio em `src/app/<modulo>/` (acesso, cadastros, clientes, frota, ordens, alertas, dashboard, certificados, caixas); página pública separada em `src/consulta/`; design system em `src/components/ui/`. Rotas em [src/app/routes.tsx](frontend/src/app/routes.tsx) e [src/App.tsx](frontend/src/App.tsx) (árvores `/app` e `/consulta` lazy-loaded).
- **Testes**: backend usa SQLite in-memory (`conftest.py`), espelhando o nome do alvo (`test_<modulo>.py`). Frontend usa Vitest + Testing Library, com `*.test.ts(x)` ao lado do arquivo.

### Changelog visível ao usuário
O changelog exibido na sidebar do app é **editado à mão** em [frontend/src/app/changelog/data.ts](frontend/src/app/changelog/data.ts) (ordem decrescente, versão mais nova primeiro; a primeira entrada vira a versão atual). Atualize-o ao concluir uma release com mudanças visíveis ao usuário.

## Commits & versionamento

**Convenção de commit** (Conventional Commits, em **português sem acentos** — mensagens em ASCII):
```
tipo(escopo): descricao curta no imperativo
```
- **Tipos** usados: `feat`, `fix`, `docs`, `refactor` (mudança interna sem alterar comportamento — ex.: remover duplicação, extrair util).
- **Escopos** comuns: `cert`, `frota`, `ux`, `ui`, `changelog`, `plan`, `spec` (use o módulo/área afetada).
- Assunto de **uma linha só** — sem corpo e **sem trailer de co-autor**. Para nota de versão pode usar travessão `—` (ex.: `docs(changelog): v1.5.0 — certificado com campos editaveis por OS`).

**Fluxo de uma entrega** (do menor ao maior commit):
1. `docs(spec): ...` — especificação (em `docs/superpowers/specs/`).
2. `docs(plan): ...` — plano de implementação (em `docs/superpowers/plans/`).
3. `feat(...)`/`fix(...)` — um ou mais commits, geralmente backend → frontend.
4. `docs(changelog): vX.Y.Z — ...` — fecha a release; **bump da versão em [data.ts](frontend/src/app/changelog/data.ts)** (a primeira entrada é a versão atual).

**Branches & push**: fases grandes vão em branch `feat/<nome>` e entram na `main` por commit de merge no formato `merge: <descricao> (vX.Y.Z) — <detalhe>`. Trabalho incremental menor é commitado direto na `main`. `push.autoSetupRemote=true` está ativo. **Só faça commit/push quando o Erick pedir.**

## Ferramentas do Claude Code (plugins instalados)

Esta máquina tem plugins do Claude Code que ampliam o que está disponível — use-os quando couber:

- **superpowers** — fluxo de desenvolvimento dirigido por skills. É a origem dos `docs/superpowers/specs/` e `plans/`. Use `brainstorming` antes de desenhar feature, `writing-plans` para planejar, `test-driven-development` ao implementar e `verification-before-completion` antes de afirmar que algo está pronto.
- **context7** (MCP) — puxa documentação **atualizada** de libs direto da fonte. Use ao mexer com as versões de ponta do projeto (React 19, Tailwind v4, Vite 8, SQLAlchemy 2, Pydantic v2) em vez de confiar na memória.
- **LSP** (Pyright + TypeScript) — inteligência de código real: `hover`, `goToDefinition`, `findReferences`, `documentSymbol`. Prefira o LSP a varrer arquivos no escuro ao navegar tipos/símbolos. Requer os binários `pyright-langserver` e `typescript-language-server` no PATH (via npm).
- **code-review** — revisão automatizada do diff (espelha a skill `/code-review`); use antes de fechar uma feature.
- **semgrep** + **Security Guidance** — varredura estática de vulnerabilidades e guia de libs seguras. Relevante aqui por causa de JWT, isolamento de tenant e upload de arquivos.
- **commit-commands** — `commit` / `commit-push-pr` seguindo a convenção (lembrar: PT-BR sem acentos, uma linha — ver seção acima).
- **playwright** (MCP) — automação de browser / E2E (login, abrir OS, gerar certificado) quando precisar validar fluxo ponta a ponta.
- **frontend-design** / **skill-creator** — design de UI nova e criação de skills próprias do projeto.
- **gh** (GitHub CLI) — autenticado; usado por `commit-push-pr` para abrir PRs (branches `feat/<nome>`).

## Migrações Alembic
Migrações já aplicadas em produção (`0001`–`0034`) cobrem auth, schema de OS, solicitações, caixas, certificados (modelo, por-OS, cert_overrides, configuração e cilindros), propostas, nota fiscal em PDF+XML, o registro de manutenção, as notas fiscais por caixa (`0029`, com backfill), as empresas (filiais) com o destinatário da proposta (`0030`) o estado do espelhamento da empresa no Tiny ERP (`0031`, aditiva), o mesmo estado para o Cliente destinatário de proposta (`0032`, aditiva, 23/09/2026), a função Consulta (`0033`) e o histórico de alterações de Cliente/Empresa (`0034`, cria `cadastro_historico`, aditiva, 25/11/2026). Migração que o código exige para gravar (como a `0034`, cujo histórico não é best-effort) entra em produção ANTES do deploy. ⚠️ **`0035` (faturamento em outro CNPJ, aditiva) está PENDENTE em produção** e tem de ir ANTES do deploy: o model passa a selecionar as novas colunas de `propostas`, então sem ela toda leitura de proposta estoura. Cada migração tem um propósito único e nomeado — siga o padrão `NNNN_descricao.py`.
