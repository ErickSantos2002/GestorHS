# Workflow da OS e da caixa

> Detalhe movido do CLAUDE.md da raiz (dez/2026). Regras curtas e críticas ficam lá; aqui o porquê e o histórico.

### O ciclo de negócio e o workflow da OS
A Ordem de Serviço avança **linearmente** por fases, cada uma de responsabilidade de uma função. O grafo de transições está centralizado e puro (sem I/O) em [backend/app/core/os_workflow.py](../../backend/app/core/os_workflow.py):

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

**Reabrir caixa encerrada cria uma caixa NOVA** (`POST /caixas/{id}/reabrir`, Expedição/Administrador, dez/2026): só caixa finalizada (8) ou arquivada (`fase = None`). A nova nasce no Recebido com uma OS por aparelho, herdando só o cadastro (`_HERDA_DA_OS` em [caixas.py](../../backend/app/api/caixas.py)); calibração, certificado, nota, aceite e pagamento recomeçam. As **fotos** voltam como **cópia** (arquivo novo em `os/{nova_os}` via `storage.copiar_arquivo`, para excluir uma não apagar a outra); registro sem arquivo em disco fica de fora, e se o commit cair os arquivos copiados são apagados. A antiga não muda (só ganha log apontando para a nova). Na caixa cancelada todas as OS estão na 9, e quem separa a OS cancelada **sozinha**, que não volta, é o log `"OS cancelada: ..."` gravado só por `POST /ordens/{id}/cancelar` — mudar esse texto quebra a reabertura. Aparelho com OS ativa em outra caixa → 409, sem criar nada.

**Separar OS em caixa nova mantém a fase** (`POST /caixas/{id}/separar`, Expedição/Administrador, dez/2026): para aparelhos de clientes diferentes que chegaram juntos. Recebe `{ordens: [ids]}` e cria UMA caixa nova com a `data` e a `fase` da original, só nas fases **4, 5, 6** (`core/separar_caixa.py` — do Financeiro em diante nota e pagamento são da caixa inteira). As OS levam tudo (calibração, certificado, fotos, desfecho); a original precisa ficar com ao menos uma OS ativa. ⚠️ **No Pós-Vendas recusa deixar qualquer das duas caixas 100% Módulo** (`caixa_pula_posvendas`): `PROXIMA_SO_MODULO` não tem a 6, e a caixa ficaria sem saída. O principal de cada lado sai de `principal_apos` (mantém o da original se ele ainda tem OS ali, senão o cliente único, senão `None`) — nunca um principal que saiu da caixa. Reespelha o TaskHS das duas e, se já saiu do Laboratório, cria o card do GrowthHS da nova. ⚠️ **O card da ORIGINAL no GrowthHS não perde os aparelhos** — o CRM é create-or-return por `external_id` e não atualiza card existente; a tela avisa para tirar à mão.

**Concluir o laboratório exige o certificado do tipo de serviço da OS** (`C` → certificado de calibração, `M` → relatório de manutenção, `A` → os dois). Os desfechos `liberado` e `sem_conserto` saem sem documento — é para isso que existem.

Ao concluir o laboratório, os dados de calibração são **espelhados** no registro da frota do cliente (`equipamento_cliente`/`historico_equipamento`).

⚠️ **O espelhamento é só para OS que TÊM calibração** (`"C" in tipos_para(ordem)` — tipos `C`, `A` e o legado sem tipo). Numa OS só de manutenção (`M`) ele renovava `ult_calibragem`/`prox_calibragem` com a data da manutenção: a próxima calibração era empurrada e a garantia que mudava era a de **calibração**, não a de manutenção — 6 aparelhos afetados até 03/09/2026 (OS 11166 / caixa 997). A **garantia de manutenção** é derivada em `_ultima_manutencao` ([ordens.py](../../backend/app/api/ordens.py)) e vale desde `desfecho_lab == concluido`, simétrica à de calibração; a data base é `manutencoes.data_manutencao` (a data real do serviço), com a da OS como fallback.
