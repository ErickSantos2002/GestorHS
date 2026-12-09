# Separar OS em caixa nova, mantendo a fase — design

**Data:** 09/12/2026 · **Versão alvo:** v1.72.0

## Por quê
Aparelhos de clientes diferentes chegam juntos numa caixa, e cada cliente precisa do
próprio card no TaskHS e no CRM (GrowthHS). Hoje o "Mover" só leva a OS para uma caixa
que já existe, e caixa nova nasce sem fase (`POST /caixas`): separar pela tela faria a
OS recomeçar do Recebido. Caso que motivou: caixa 1285, OS 11830 (São Francisco do
Sul) junto com a de Paranaguá II, já em Pós-Vendas. Em 09/12/2026 havia 12 caixas
abertas com mais de um cliente (1308 e 1316 com várias OS do mesmo cliente).

## Objetivo
Na tela da caixa, marcar uma ou mais OS e separá-las numa **única** caixa nova, na
**mesma fase**, sem refazer Expedição/Laboratório, com TaskHS e CRM atualizados.

**Não-objetivos:** separar do Financeiro em diante (nota fiscal e pagamento são da
caixa e não se dividem); juntar caixas; acesso pelo agente do HS.OS (fora do
allowlist); tirar o aparelho do card antigo no CRM (o CRM é create-or-return e não
atualiza card existente — continua manual, a tela avisa).

**Anti-objetivo:** operação que possa falhar no meio deixando caixa vazia ou OS
dividida.

## Abordagens
1. **Endpoint atômico `POST /caixas/{id}/separar`** — ESCOLHIDA. Uma transação cria a
   caixa, move as OS e loga; integrações via `BackgroundTasks` como nos avanços.
2. `POST /caixas` aceitando `fase` + o "Mover" atual — descartada: não atômico, não
   dispara integrações e abriria criação de caixa em fase arbitrária.
3. Tela chamando o script `separar_os_caixa` — descartada: script só roda no container.

Seleção: o Erick escolheu **marcar várias OS → uma caixa nova** (contra "por cliente"
e "uma OS por vez", que na 1308 criaria 4 caixas).

## Design
**Backend** — `POST /caixas/{caixa_id}/separar`, corpo `{"ordens": [ids]}`, funções
Expedição e Administrador (mesmo `_escrita` do vincular), resposta `CaixaDetalhe` da
caixa **nova**, 201.
- Recusas: caixa inexistente → 404; fase fora de {4, 5, 6} → 409; lista vazia ou com
  ids repetidos → 422; OS que não é da caixa ou não está ativa → 409; sobraria zero OS
  ativa na original → 409.
- Caixa nova: `data` e `fase` da original; `obs` = nome do cliente das OS separadas
  (o da primeira, se forem vários); sem `numero_proposta`. `sincronizar_principal`
  nas duas. Log em cada OS movida e em cada OS ativa que fica.
- OS canceladas (fase 9) da original não se movem.
- Depois do commit: `agendar_espelhamento_caixa` nas duas; `agendar_card_caixa` na
  nova se `posicao(fase) > posicao(FASE_LABORATORIO)`.
- Núcleo de validação puro (sem I/O) para teste isolado.
- O script `app/scripts/separar_os_caixa.py` (não commitado) sai; o
  `payload_card_caixa` extraído de `growthhs_cards` fica só se for usado — senão
  reverte.

**Frontend** — `CaixaDetailPage`:
- Checkbox por OS ativa, visível só para quem pode (`podeSepararCaixa` em
  `roles.ts`, espelho do backend) e só nas fases 4, 5, 6.
- Botão "Separar em caixa nova (N)" com N marcadas; desabilitado se marcar todas as
  ativas.
- Modal de confirmação: o que fica / o que sai; se fase ≥ Pós-Vendas, aviso de tirar
  os aparelhos do card da caixa original no CRM.
- Sucesso → navega para a caixa nova.

**Changelog** v1.72.0; CLAUDE.md ganha uma linha na seção do workflow.

## Fica para quem constrói
Layout exato do checkbox/botão (seguir o design system em `components/ui`), nomes
internos, textos das mensagens.
