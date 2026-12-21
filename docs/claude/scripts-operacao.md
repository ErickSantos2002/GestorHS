# Scripts de operação (`backend/app/scripts/`)

> Detalhe movido do CLAUDE.md da raiz (dez/2026). Regras curtas e críticas ficam lá; aqui o porquê e o histórico.

Rode de `backend/` com a venv ativa. Quase todos **simulam por padrão** e só gravam com `--aplicar` (exceções abaixo).

```bash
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
python -m app.scripts.sincronizar_taskhs_caixas --caixas 745,749     # corrige drift do card no TaskHS (ver integracoes-taskhs-growthhs.md)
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
> em [docs/operacao-unificar-clientes-duplicados.md](../operacao-unificar-clientes-duplicados.md).

> ℹ️ **O job de vencendo roda sozinho dentro da API**, nao por cron: `app/tarefas/vencendo.py`
> cria uma task de fundo no lifespan que dispara **todo dia 1 as 8h** (fuso de SP) sobre o
> **mes corrente + o mes seguinte** — um card por CLIENTE por mes. Nasce DESLIGADO — ligue com
> `JOB_VENCENDO_ATIVO=true` no ambiente. Motivo do padrao: a maquina de desenvolvimento aponta
> para o banco de producao com a chave real. Detalhes em
> [docs/operacao-growthhs-job-mensal.md](../operacao-growthhs-job-mensal.md).

## Deploy e dependências

> ℹ️ **`openpyxl` entrou no `requirements.txt` em ago/2026** (exportação para Excel). O deploy
> no EasyPanel builda a partir do Dockerfile, então a dependência entra sozinha: mexer no
> `requirements.txt` invalida o cache da camada de `pip install`. **Efeito colateral a esperar:**
> a camada seguinte é o `playwright install --with-deps chromium`, que também perde o cache e
> baixa o Chromium de novo — esse deploy demora bem mais que o normal. Em fluxo que só faça
> `pull` de imagem pronta + restart, aí sim seria preciso reconstruir à mão.

## Scripts de uso único

> ℹ️ **Scripts de uso único** ficam em `app/scripts/` junto com os recorrentes, mas
> não precisam rodar de novo — são o registro do que foi corrigido à mão em produção
> e todos são idempotentes: `corrigir_cnpj_proposta_99`, `corrigir_prox_calibragem`,
> `resgatar_os_sem_caixa`, `importar_servicos_manutencao`, `normalizar_servicos_manutencao`,
> `corrigir_calibracao_de_os_manutencao`, `unificar_markx_mercury`,
> `reverter_posvendas_phoebus_modulo`, `encerrar_caixas_despachadas` (145 caixas / 325 OS
> com card já em Despachado, fechadas em 26/11/2026 com o marcador
> `FINALIZADA PELO TI - FORA DO FLUXO 26/11/26` em `cod_retorno`).
> **Todos simulam por padrão** e só gravam com `--aplicar`.
