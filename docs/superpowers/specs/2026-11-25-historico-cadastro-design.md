# Histórico de alterações do cadastro (Cliente e Empresa)

Data: 25/11/2026

## Por quê

Quando o endereço de um cliente muda, o anterior se perde. Isso acontece por dois caminhos:

- o Laboratório (Henrique) corrige o endereço na tela de Clientes quando a nota que chega com o
  aparelho traz um endereço diferente;
- o setor de Serviços confirma o endereço ao montar a proposta, e o modal da proposta grava o
  bloco `destinatario` por cima do cadastro (`_aplicar_destinatario` em
  `core/proposta_servico.py`).

O pedido é que **toda alteração no cadastro gere um registro**: o que mudou, o valor anterior e
o novo, quem alterou, quando e por onde. A pergunta que o pessoal quer responder é **"por quais
endereços este cliente já passou?"**, por isso o endereço tem destaque na tela.

## Metas

- Registrar toda alteração **e a criação** de `Cliente` e de `Empresa` (filial) feitas pelo
  ORM, com o diff campo a campo.
- Cada registro diz quem alterou (o usuário interno; pelo token do Guardi, o dono `via <bot>`),
  quando e a origem.
- Mostrar o histórico na tela, com o bloco de endereço "anterior → novo" em destaque.

## Fora do escopo

- **O que já se perdeu não volta.** O histórico começa no deploy. Não haverá backfill, nem
  pela cópia congelada `propostas.destinatario`.
- O SQL cru dos scripts administrativos (`unificar_clientes`, encerramentos ENC-ADM) não é
  capturado. Nenhum deles altera endereço. O motivo fica documentado no CLAUDE.md.
- Não há como desfazer ou restaurar a partir do histórico. Ele é só leitura.
- O Portal do cliente não vê o histórico.

## Anti-metas

- O histórico **não pode** depender de cada rota lembrar de gravar. Uma rota nova que altere o
  cadastro precisa ficar coberta sem código extra (é o motivo da abordagem escolhida).
- Ruído técnico não entra: os campos `tiny_id`, `tiny_status`, `tiny_erro`, `tiny_em`,
  `updated_at` e `created_at` são ignorados. O worker de reenvio ao Tiny roda a cada 10 min e
  encheria a linha do tempo.
- Um registro sem diff real (salvar o mesmo valor) não é gravado.
- Falha ao gravar o histórico **não** é best-effort: se a linha de histórico não grava, a
  alteração do cadastro também não. Está na mesma transação e no mesmo flush. Perder o rastro em
  silêncio é exatamente o problema que estamos resolvendo.

## Abordagens consideradas

| | Abordagem | Trade-off | Decisão |
|---|---|---|---|
| A | Registro explícito em cada rota que grava (tela de Clientes, Empresas, proposta, criar empresa pela proposta) | Simples de ler, mas cada caminho novo precisa lembrar de chamar; o primeiro que esquecer volta a perder dado em silêncio | Descartada |
| **B** | **Gancho `before_flush` do SQLAlchemy captura alterações em `Cliente`/`Empresa`; a rota só declara o contexto (usuário, origem)** | Cobre caminho novo sem esforço; não pega SQL cru (nenhum script altera endereço) | **Escolhida pelo Erick** |
| C | Trigger no Postgres | Pega tudo, mas não sabe quem nem por onde, e os testes (SQLite) não o exercitam | Descartada |

## Desenho

### Tabela `cadastro_historico` (migração `0034`, aditiva)

| coluna | tipo | nota |
|---|---|---|
| `id` | PK | |
| `tipo` | `String(10)` NOT NULL | `cliente` \| `empresa` (CHECK) |
| `cadastro_id` | `Integer` NOT NULL | **sem FK, de propósito**: o histórico sobrevive à exclusão e à unificação do cadastro, e `unificar_clientes` (que recusa FK fora da sua lista) não precisa mudar |
| `acao` | `String(10)` NOT NULL | `criado` \| `alterado` \| `excluido` \| `unificado` (CHECK) |
| `quando` | `DateTime(timezone=True)` NOT NULL | UTC |
| `usuario` | `Integer` nullable, FK `usuarios.id` ON DELETE SET NULL | nulo quando não há usuário (script, job) |
| `usuario_nome` | `String(100)` nullable | cópia do nome na hora, para o rótulo não mudar nem sumir depois |
| `origem` | `String(100)` NOT NULL | texto legível, ver abaixo |
| `alteracoes` | JSON NOT NULL | `{campo: [antes, depois]}`; em `criado`, `antes` é `null` |

Índice em `(tipo, cadastro_id, quando)`.

### Captura (núcleo)

- O núcleo puro fica em `app/core/historico_cadastro.py`. Ele define os campos monitorados de
  cada modelo (todas as colunas, menos as ignoradas acima) e a função que monta o diff a partir
  do `inspect(obj).attrs[campo].history`.
- O gancho `before_flush` é registrado uma vez na `Session` e percorre `session.new` e
  `session.dirty` filtrando `Cliente` e `Empresa`. Para os objetos novos, o `id` ainda não
  existe no `before_flush`. Por isso o cadastro novo gera a linha num `after_flush`, ou num
  segundo passo, quando o id já está atribuído; a escolha exata fica com quem implementar.
- **Comparação normalizada:** `None` e `""` contam como iguais, para o modal que manda string
  vazia não gerar um registro falso. `numero` do Cliente é `BigInteger` e o da Empresa é string:
  o diff compara o valor como está no modelo.

- **Um registro por cadastro por TRANSAÇÃO, não por flush** (decisão do Claude, levantada na
  revisão). Uma mesma requisição dá vários flushes: `criar_empresa`/`atualizar_empresa`,
  `_congelar_destinatario`, e o `agendar_tiny` depois do commit. Para não gerar dois cartões
  para uma ação do usuário, o gancho **acumula** o diff em `session.info`, com chave
  `(tipo, id)`, mesclando `antes` do primeiro flush com `depois` do último. As linhas são
  gravadas uma vez, logo antes do commit. Se o `depois` final voltar ao `antes`, o campo sai do
  diff. Um rollback descarta o acumulado.
- **Matriz da filial com nome congelado** (decisão do Claude). O campo `cliente` da Empresa é
  gravado como `{"id": 12, "nome": "Grupo X"}` em cada lado, com o nome resolvido na hora, pelo
  mesmo motivo do `usuario_nome`: o JSON não se refaz depois. `cgc`/`cpf` continuam duas chaves
  no JSON, e a tela as mostra juntas como "Documento".

### Exclusão e unificação (decisão do Erick)

- **Excluir** (`DELETE /clientes/{id}`, `excluir_protegido`; o mesmo para Empresa, se houver
  caminho de exclusão) grava `acao = excluido`, com o **cadastro completo** no momento em
  `alteracoes` (`{campo: [valor, null]}`). Assim o último endereço fica guardado. O gancho pega
  isso por `session.deleted`.
- **Unificar** (`app.scripts.unificar_clientes`): antes de apagar o absorvido, o script
  **reaponta** as linhas de `cadastro_historico` do absorvido para o sobrevivente
  (`UPDATE ... SET cadastro_id = <manter>`), depois grava no sobrevivente
  `acao = unificado`, com `origem = "Script unificar_clientes"` e, em `alteracoes`, o id e o
  cadastro completo do absorvido. A linha do tempo do sobrevivente passa a mostrar os endereços
  do duplicado. O `excluido` que o gancho geraria para o absorvido é suprimido nesse caminho, já
  que o `unificado` o substitui. Como o script apaga por SQL cru, o gancho nem dispararia:
  confirmar na implementação.
- **Endpoint para cadastro inexistente:** 404, igual ao `GET` do cadastro. O histórico de um
  cliente excluído fica no banco, sem tela, e isso é aceito.
- Tela: `excluido` não aparece (o cadastro sumiu). `unificado` aparece como cartão próprio:
  "Absorveu o cadastro #X (nome), endereço: ...".

### Contexto (quem e por onde)

- O contexto fica em `session.info["historico"] = {"usuario": Usuario|None, "origem": str}`.
- Um helper declara o contexto, por exemplo
  `definir_contexto(db, usuario, origem)`.
- Sem contexto declarado, grava `origem = "desconhecida"` e `usuario = NULL`. **Nunca deixa de
  gravar.**
- Origens que cada caminho declara:
  - `PATCH /clientes/{id}` e `POST /clientes` → `"Tela de Clientes"`
  - `POST/PUT /empresas`, `desativar`, `reativar` → `"Tela de Empresas"`
  - criar, editar ou duplicar proposta → `"Proposta <numero>"`. Na criação o número já existe
    antes do flush (`proximo_numero`); se não existir, vale `"Proposta nova"`.
  - scripts → `"Script <nome>"`
  - Guardi → mesma origem da rota, e o `usuario_nome` leva `via <bot>`, coerente com o
    `registrar_log`.
- A marca do contexto nas rotas que já pegam o usuário é trivial. Nas que hoje descartam o
  usuário (`_: Usuario = Depends(...)`), é preciso passar a nomeá-lo.

### API

- `GET /clientes/{id}/historico` e `GET /empresas/{id}/historico` devolvem a lista em ordem
  decrescente de `quando`, com `{id, acao, quando, usuario_nome, origem, alteracoes}`.
- **Permissão:** qualquer usuário interno logado (`get_current_usuario`), igual ao `GET` do
  cadastro. Fica fora do allowlist do agente: pelo Guardi dá 403, como toda rota não listada.
- Sem paginação no começo. Um cadastro muda poucas vezes; se crescer, entra depois.

### Tela

- **Cliente:** uma aba nova "Histórico" no `ClienteLayout`, ao lado de Dados e Equipamentos.
- **Empresa:** não há página de detalhe (a edição é por modal em `EmpresasPage`). Entra um botão
  "Histórico" na linha ou no modal, que abre o mesmo componente num painel. A forma exata fica
  com quem implementar.
- **Componente compartilhado `HistoricoCadastro`:** uma linha do tempo, um cartão por registro.
  Cada cartão mostra:
  - **Cabeçalho:** data e hora (fuso de SP), quem e a origem.
  - **Bloco de endereço em destaque, quando algum campo de endereço mudou:** o endereço
    anterior completo → o novo completo, numa linha só, montados com os campos de endereço
    (`endereco`, `numero`, `complemento`, `bairro`, `municipio`, `estado`, `cep`). Para montar o
    endereço "anterior completo" quando só um campo mudou, o frontend parte do cadastro
    atual e desfaz os diffs do mais novo para o mais antigo. Isso funciona também para o
    cadastro anterior ao deploy, que não tem registro `criado`.
  - **Demais campos:** em lista, no formato `Campo: antes → depois`, com os rótulos em
    português.
  - O cartão de `criado` mostra o endereço inicial.

```
┌ 25/11/2026 14:32 · Henrique · Tela de Clientes ─────────────┐
│ ENDEREÇO                                                     │
│ Rua A, 100 — Centro, Vitória/ES 29000-000                    │
│   → Av. B, 2500, Galpão 3 — Civit, Serra/ES 29168-000        │
│ Telefone: (27) 3333-0000 → (27) 99999-0000                   │
└──────────────────────────────────────────────────────────────┘
```

### Testes

- **Núcleo:** o diff e a normalização de `None`/`""`.
- **Gancho:** a alteração gera a linha, salvar sem mudança não gera, a criação gera `criado`, e
  os campos `tiny_*` sozinhos não geram nada.
- **Por caminho:**
  - `PATCH /clientes`;
  - `PUT /empresas`;
  - proposta para cliente;
  - proposta para empresa existente;
  - `nova_empresa` pela proposta;
  - duplicar proposta, que não deve gerar registro por não trazer bloco;
  - origem e usuário corretos em cada um.
- **Sem contexto:** grava `desconhecida`.
- **Endpoints:** a ordem e a permissão de leitura.
- **Frontend:** a reconstrução do endereço anterior e a renderização do bloco em destaque.

## Fica com quem implementar

- `before_flush` versus `after_flush` para os objetos novos.
- A forma de abrir o histórico na página de Empresas.
- Os rótulos em português dos campos, com um mapa único por modelo.
- A posição exata do registro do evento, que deve ser uma vez por engine/Session e valer também
  no SQLite dos testes.

## Documentação

- CLAUDE.md: uma seção curta sobre o histórico do cadastro. Ela registra:
  - que é automático;
  - que o SQL cru escapa dele;
  - que `cadastro_id` é sem FK de propósito;
  - que rota nova deve declarar a origem.
- Changelog: a versão seguinte (v1.68.0).
