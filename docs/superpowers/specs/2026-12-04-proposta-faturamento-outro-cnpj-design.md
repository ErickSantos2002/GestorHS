# Proposta faturada em outro CNPJ — design

Data: 04/12/2026 · Status: rascunho para aprovação

## Por quê

A proposta #644 é do GNL BRASIL LOGISTICA S.A., CNPJ 47.548.779/0004-90 (cliente 1822), dono dos
aparelhos. O GNL quer a **nota fiscal em outro CNPJ**, e o sistema não tem onde registrar isso. Hoje
a única saída é trocar o destinatário, mas isso desmonta a proposta: os aparelhos vêm da frota do
destinatário, e a caixa e o GrowthHS olham `propostas.cliente`.

O GNL tem três cadastros no GestorHS, todos já no Tiny: 0001-48 (id 1316), 0002-29 (id 1503) e
0004-90 (id 1822). O CNPJ de faturamento provavelmente é um deles, mas o caso vale para qualquer
cliente.

## Objetivo

- A proposta pode ter, opcionalmente, um **cadastro de faturamento** (Cliente ou Empresa) diferente
  do destinatário.
- O PDF deixa explícito: **os equipamentos são do destinatário (CNPJ A) e o faturamento é no cadastro
  B (CNPJ B)**.
- O Financeiro encontra o cadastro de faturamento no Tiny para emitir a nota.
- **O Financeiro não tem como não ver**: o aviso aparece em todo lugar onde ele trabalha a caixa
  (tela da caixa, botão "Marcar como Faturada" e card do TaskHS), não só no PDF.

## Fora do escopo

- **A REGRA de "Marcar como Faturada", `conferir()`/`clientes_da_caixa()` (troca de proposta da
  caixa) e o inbound do GrowthHS continuam olhando só o destinatário** (decisão do Erick). A caixa é
  do dono dos aparelhos. O faturamento só **aparece** nesses lugares (ver "Onde o Financeiro vê"), não
  muda nenhuma trava.
- Editar os dados do cadastro de faturamento pela proposta. Corrige-se na página Clientes/Empresas.
- Cadastrar um CNPJ novo pela proposta. Se não existir, cadastra-se antes em Clientes ou Empresas.
- Exibir o faturamento na listagem de propostas, na busca ou na planilha exportada.
- Mexer no "endereço de entrega", que continua texto livre.

## Anti-objetivos

- O PDF de uma proposta já enviada mudar porque alguém editou um cadastro depois. O faturamento é
  congelado, igual ao destinatário.
- O faturamento contaminar regras que dependem do dono dos aparelhos (frota, caixa, aceite).
- Uma segunda fonte de verdade para o destinatário.

## Abordagens consideradas

- **A — Vínculo separado com cópia congelada (escolhida).** Duas FKs (`faturar_cliente`,
  `faturar_empresa`) e uma cópia JSON `faturamento` escrita só pelo servidor. Segue o padrão do
  `destinatario` e reaproveita `vinculo_do_cadastro`.
- **B — Vínculo sem cópia, PDF lendo o cadastro ao vivo.** Menos código, mas contraria a regra de
  congelamento adotada com as Empresas: editar o cadastro mudaria o PDF de uma proposta antiga.
- **C — Trocar o destinatário pelo CNPJ de faturamento e puxar os aparelhos de outro cliente.**
  Quebra a validação da frota e o vínculo da caixa/GrowthHS com `propostas.cliente`. Descartada.

## Design

### Dados — migração `0035_proposta_faturamento.py` (aditiva)

Em `propostas`:

| coluna | tipo | |
|---|---|---|
| `faturar_cliente` | Integer FK `clientes.id` `ON DELETE SET NULL`, nullable, index | |
| `faturar_empresa` | Integer FK `empresas.id` `ON DELETE SET NULL`, nullable, index | |
| `faturamento` | JSON nullable | cópia congelada; só o servidor escreve |

No máximo uma das duas FKs fica preenchida. Não existe booleano "faturamento diferente": ele está
ligado quando `faturamento` não é nulo. Isso evita o estado incoerente de checkbox ligado sem dado
que o `endereco_entrega_diferente` permite.

⚠️ **Três FKs novas apontando para cadastro.** `clientes.id` passa de 14 para **15 colunas**
referenciando-o, e `unificar_clientes` **recusa** quando acha FK fora da lista dele. A lista do script
e o CLAUDE.md têm de ganhar `propostas.faturar_cliente`. A FK para `empresas.id` deve ser conferida
contra qualquer rotina que apague ou unifique Empresas.

Como a migração é aditiva e o código só escreve nas colunas quando a proposta tem faturamento, a
ordem de deploy segue o padrão: **`0035` em produção antes do deploy**, porque o model passa a
selecionar as colunas.

### Payload

Novo campo opcional em `PropostaCreate` e `PropostaUpdate`:

```
faturamento: Optional[FaturamentoVinculoIn]   # {tipo: "cliente"|"empresa", id: int}, extra="forbid"
```

- **Criar:** ausente ou `null` = sem faturamento.
- **PUT:** campo **ausente** não mexe (`model_fields_set`). `null` explícito **remove** (zera as duas
  FKs e a cópia). `{tipo, id}` (re)vincula e **recongela a cópia a partir do cadastro atual**. O modal
  sempre manda o campo, então salvar pela tela também pega correções feitas no cadastro, como já
  acontece com o destinatário.
- O congelamento usa `ps.vinculo_do_cadastro(db, tipo, id)`, que só aponta e nunca escreve. A cópia
  é o `dados_destinatario(...)` do cadastro **acrescido de `inscricao_estadual`** (`insc_est`, que
  Cliente e Empresa têm). *Decisão minha:* a chave entra **só na cópia do faturamento**.
  `dados_destinatario` não muda, e o PDF sem faturamento continua idêntico, também para propostas
  salvas depois do deploy.
- *Decisão minha:* se o PUT reenvia **o mesmo `{tipo, id}` já gravado** e o cadastro foi desativado
  depois, **mantém a cópia atual sem erro**. Sem isso, a proposta não poderia mais ser editada nem
  para corrigir um preço. A recusa 409 por cadastro desativado vale só para vínculo novo ou trocado.
  Se a FK virou nula (cadastro apagado ou unificado, com `SET NULL`) e a cópia ficou, o modal mostra a
  cópia com o aviso "cadastro de faturamento não existe mais", **não manda o campo** (o servidor
  preserva a cópia) até o usuário trocar ou remover.

Recusas:
- cadastro inexistente → 422; cadastro desativado → 409 (as mesmas de `vinculo_do_cadastro`);
- **faturamento igual ao destinatário** (mesmo tipo e id) → 422, "faturamento igual ao destinatário";
- proposta faturada → 409 (trava do PUT que já existe).

O faturamento não precisa ser do mesmo grupo (mesma raiz de CNPJ) do destinatário: qualquer Cliente
ou Empresa ativo serve.

### Duplicar

A nova proposta leva as FKs e a **cópia congelada** da original tal como estão, sem recongelar. É a
mesma regra do destinatário no duplicar.

### Tiny

Ao criar, editar ou duplicar com faturamento, se o cadastro de faturamento **não tiver `tiny_id`**:
marca `tiny_status = 'pendente'` e agenda o sync (`sincronizar_cliente` para Cliente, que só cria ou
adota; `sincronizar_empresa` para Empresa). Com `tiny_id`, nenhuma chamada, porque a proposta não
altera o cadastro e não há o que reenviar. O worker de pendentes já cobre a falha.
*Decisão minha:* cadastro em **`tiny_status = 'erro'` fica como está**, sem marcar `pendente` nem
agendar. Erro é uma recusa que não muda sozinha, e repetir gastaria chamada para sempre (mesma regra
do worker).
**Cliente inativo não entra**: ele já é recusado com 409 antes disso.

### Agente (Guardi)

Minha decisão: `POST`/`PUT /propostas` pelo agente aceitam `faturamento` no mesmo formato
`{tipo, id}`, já que é só vínculo, igual à única forma de destinatário que o agente pode mandar.
**Nada agenda o Tiny a partir do agente** (regra da fase 2c). `test_agente_capacidades.py` não muda,
porque as rotas são as mesmas.

### Saída

`PropostaOut` ganha `faturamento: Optional[dict]` (a cópia) e `faturar_cliente`/`faturar_empresa`. O
`snapshot_proposta` das versões inclui `faturamento_nome` e `faturamento_documento`, para o
histórico de versões mostrar a troca.

### PDF (`proposta_pdf.py`)

- A tabela de endereço passa a ter **uma coluna por bloco presente**, nesta ordem: **"Cliente
  (equipamentos)"**, **"Faturamento"** e **"Endereço de Entrega"**. Pode ficar com 1, 2 ou 3 colunas.
  Sem faturamento, o título "Endereço do Cliente" e o layout de hoje não mudam, e as propostas
  existentes saem idênticas.
- A coluna Faturamento mostra, da cópia: razão social, CNPJ/CPF, inscrição estadual (se houver),
  endereço, cidade/UF/CEP, fone e e-mail.
- Logo abaixo da tabela, com faturamento, uma linha em destaque:
  > *Os equipamentos desta proposta pertencem a **{destinatário}** (CNPJ {A}). O faturamento será
  > emitido em nome de **{faturamento}** (CNPJ {B}).*

  *Decisão minha:* o rótulo segue o documento ("CNPJ" com 14 dígitos, "CPF" com 11), e o parêntese
  some quando o lado não tem documento. A linha sai sempre que houver faturamento.

### Modal (`PropostaModal.tsx`)

- Abaixo do destinatário, um checkbox **"Faturar em outro CNPJ"**. Ligado, ele mostra a mesma busca de
  Clientes/Empresas (`GET /propostas/destinatarios`), sem a opção "Cadastrar empresa", e um resumo
  só de leitura do cadastro escolhido (nome, documento, cidade/UF), com "trocar".
- Desligar o checkbox manda `faturamento: null`. Ligado sem cadastro escolhido, o salvamento fica
  bloqueado com uma mensagem.
- Se o usuário escolher o próprio destinatário, o modal avisa antes (o servidor também recusa).
- Ao abrir uma proposta existente, o checkbox vem ligado quando `faturamento` não é nulo.

### Onde o Financeiro vê

O Erick pediu "a melhor maneira para que não haja dúvidas" e deixou a escolha comigo. *Decisão minha:*
o aviso aparece nos três lugares por onde o Financeiro passa.

1. **Tela da caixa: `PropostaCaixaCard`.** Com faturamento, um bloco em destaque (cor de alerta,
   não de erro) no topo do card:
   > **Faturar em outro CNPJ:** {faturamento.nome} — CNPJ {doc} · IE {ie}
   > Equipamentos de {destinatário} — CNPJ {doc}

   Não precisa de rota nova: `GET /caixas/{id}/proposta` já devolve `PropostaOut`, que ganha
   `faturamento`.
2. **Botão "Marcar como Faturada".** Com faturamento, a confirmação repete o CNPJ de faturamento
   ("A nota foi emitida em {nome} — CNPJ {doc}?") antes de marcar. A regra do endpoint não muda.
3. **Card do TaskHS, obs4 (seção Financeiro).** A primeira linha da obs4 passa a ser
   `FATURAR EM: {nome} — CNPJ {doc}`, antes das linhas de nota fiscal. `_montar_payload_caixa`
   ([espelhamento.py](../../../backend/app/api/espelhamento.py)) já carrega a `Proposta` da caixa
   para o link: passa `faturamento=p.faturamento` a `montar_obs_caixa` → `_sec_financeiro`. Sem
   faturamento, a obs4 sai byte a byte igual à de hoje. O teste tem de percorrer a corrente inteira
   (HTTP → `agendar_espelhamento_caixa` → `_montar_payload_caixa` → obs4), como
   `test_anexar_nota_fiscal_reagenda_card`. Teste que chama `montar_obs_caixa` direto não pega um
   `faturamento=` esquecido.
   - **Reespelhar quando o faturamento muda.** Se um PUT ou criação altera o faturamento (vínculo,
     troca ou remoção), agenda `agendar_espelhamento_caixa` para as caixas com
     `numero_proposta == proposta.numero` **na fase 10** (constante `FASE_FINANCEIRO`, nunca ID cru). Caixa da fase 6 **não** é
     reespelhada (a obs4 ainda não aparece e o sync arrastaria cards movidos à mão), nem a da fase 7 em diante: o sync pela fase pode
     arrastar de volta um card que a expedição já moveu (ver CLAUDE.md, "Sync do TaskHS regride o
     card"). A troca do número da proposta na caixa já reespelha o card, então isso fica coberto.
   - Não vale para o board do GrowthHS (comercial), que fica fora.

## Testes

- Backend: criar, editar (ausente, `null`, troca), recongelar, duplicar, as três recusas, agente
  aceitando sem agendar o Tiny, agendamento do Tiny com e sem `tiny_id`, snapshot de versão, e o PDF
  com 1, 2 e 3 colunas e a frase. Garantir que o PDF sem faturamento não mudou.
- `unificar_clientes` reaponta `propostas.faturar_cliente`.
- Frontend: checkbox, busca, payload `null` ao desligar, bloqueio sem cadastro escolhido, bloco de
  destaque no `PropostaCaixaCard` e confirmação do "Marcar como Faturada" citando o CNPJ.
- obs4 pela corrente inteira, com e sem faturamento. Reespelhamento só na fase 10.

## Fica com quem implementar

- O texto exato e o estilo da linha em destaque e das colunas do PDF, desde que caibam em A4 com
  três colunas.
- Extrair ou não a busca do destinatário num componente reaproveitável.
- O changelog (release minor, v1.69.0).
