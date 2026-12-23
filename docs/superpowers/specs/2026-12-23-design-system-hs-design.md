# GestorHS no Design System da Health & Safety

**Data:** 23/12/2026 · **Situação:** aprovado pelo Erick em 23/12/2026, com as cinco correções no oficial

## Intenção

O GestorHS nasceu verde, com o visual do TaskHS antigo (`DESIGN_SYSTEM.md`), porque a casa ainda não tinha um design system consolidado. Hoje tem. O objetivo é o GestorHS ficar no mesmo padrão visual dos outros sistemas da H&S.

**Referências**
- Oficial: artefato "Health & Safety Design System" no Claude Design, `0c47de76-844c-4884-a7e3-8763b77e3ead`, versão `1796832503-9346`. Valem os tokens (`project/tokens/`), os componentes (`project/components/`) e o guia (`project/guidelines/adocao.md`).
- HelpHS: referência da casca (`frontend/src/components/layout/Sidebar.tsx` e `Topbar.tsx`) e dos nomes de classe (`frontend/tailwind.config.js`).
- HS.OS: referência de como copiar os tokens com `ORIGEM.md` e teste de hash.

## Objetivos

1. Cores, fonte, cantos, sombras e estados iguais ao design system, nos dois temas.
2. Menu lateral e topo no desenho do HelpHS.
3. Todas as telas em nomes semânticos, sem cor antiga nem hexadecimal solto.
4. Um teste que impeça o sistema de divergir de novo.

## Fora do escopo

- PDFs e modelos (certificados, manutenção, propostas): saem do backend e não mudam.
- Cores das fases da OS: vêm do banco (`fase.cor`) e não mudam.
- Regras de negócio, rotas, permissões, API e textos de tela, salvo os citados aqui.
- Redesenho do conteúdo das telas: a disposição de campos, tabelas e abas fica.
- Mexer nas cópias de tokens do HelpHS, do HS.OS ou de outro sistema.

## O que seria um fracasso

- "Em dia" ou "Ativo" aparecer azul, ou uma ação aparecer verde como se fosse status.
- Texto ilegível em um dos temas.
- Alguém perder acesso a um item de menu, ou ver um que não via.
- Produção com metade das telas verdes e metade azuis.

## Caminhos considerados

1. **Migrar tudo (escolhido pelo Erick).** Copiar os tokens, refazer os componentes comuns e a casca, e trocar os nomes antigos em todas as telas. Diff grande e conferência em dois temas, mas o código fica limpo e protegido por teste.
2. **Camada de tradução.** Manter os nomes antigos apontando para as cores novas. Mais rápido, mas `text-slate-100` passaria a significar "texto escuro no claro".
3. **Publicar tela por tela.** Descartado: a equipe veria telas verdes e azuis misturadas durante dias.

O alcance "visual e menu" também foi escolha do Erick, contra "só o visual".

## Desenho

### 1. Tokens

- `frontend/src/design-system/`: cópia byte a byte dos sete arquivos oficiais (`styles.css` e `tokens/*.css`), com `ORIGEM.md` (versão e SHA-256) e teste de hash como o do HS.OS. Não se edita ali.
- `.gitattributes`: forçar `eol=lf` nessa pasta. Hoje é `text=auto`, e o CRLF do Windows quebraria o hash.
- `index.css`: sai o `@theme` verde, a DM Sans, a inversão de `text-slate-*` no claro e o `.glow-primary`. Entra um `@theme inline` ligando os nomes abaixo aos tokens.

**Armadilha do Tailwind v4.** As utilitárias ficam em `@layer utilities`, e CSS fora de camada sempre vence CSS em camada. O `base.css` oficial tem `a`, `a:hover` e `h1–h4` com cor própria; importado sem camada, atropelaria o `text-*` de todo link e título. O design system entra na camada `base`, depois do Tailwind. O `@import` da fonte (Google Fonts) dentro de `typography.css` precisa sobreviver a isso: conferir **no CSS gerado pelo build**. Se não sobreviver, carregar a mesma fonte por `<link>` no `index.html`. O sublinhado automático de `a:hover` é neutralizado como no HS.OS: link de texto declara o seu.

### 2. Nomes de classe

Os mesmos do HelpHS, para quem trabalha nos dois sistemas achar o mesmo vocabulário. A cópia dele tem tokens que o oficial não tem (`--border-control`, `--action-danger`, `--chart-*` e outros): código trazido de lá só pode usar o que está na tabela abaixo ou no oficial.

| Hoje | Passa a ser |
|---|---|
| `bg-background` | `bg-surface-base` |
| `bg-background-surface`, `bg-background-sidebar` | `bg-surface` |
| `bg-background-elevated` | `bg-surface-elevated` |
| `border-border`, `divide-border`, `bg-border` | `border-borda`, `divide-borda`, `bg-borda` |
| `text-slate-100` | `text-conteudo-heading` |
| `text-slate-200`, `text-slate-300` | `text-conteudo` |
| `text-slate-400`, `text-slate-500`, `text-slate-600` | `text-conteudo-muted` |
| `placeholder-slate-500` | `placeholder:text-conteudo-muted` |
| `text-primary` em link | `text-conteudo-link` |
| `text-primary` em item ativo, ícone, spinner | `text-action` |
| `bg-primary` + `text-white` | `bg-action` + `text-on-primary` |
| `bg-primary-600` (hover) | `bg-action-hover` |
| `bg-primary/10`, `bg-primary/15` | `bg-action-tint` em item ativo; `bg-tint-primary` em selo |
| `text-danger`, `text-warning`, `text-info` | `text-on-tint-danger`, `-warning`, `-info` |
| `bg-danger/10` e equivalentes | `bg-tint-danger` e equivalentes |
| `ring-primary*` | `ring-action`, 2px, em `focus-visible` |
| `accent-primary` | `accent-action` |

- `text-faint` não é usado para texto que informa: não passa no contraste.
- As tintas já têm 15% de opacidade e nunca recebem modificador (`bg-tint-danger/20` some).
- A troca é automatizada por script descartável, que não vai para o repositório. O que depende do sentido (`text-primary`, `bg-primary/10`, amarelos, verdes, vermelhos e os 125 `<button>` crus) é revisado à mão.

### 3. Azul é ação, verde é status bom

Hoje os dois são `primary`. O `Badge` ganha o tom `success`.

- **`success` (verde):** Ativo/Ativa, Em dia (frota e consulta pública), Faturada, Em garantia, "Em uso" e integração com sucesso ou ativa. Também a caixa sem pendência no laboratório e a mensagem de sucesso em Minha conta.
- **`primary` (azul):** Calibração, Administrador, versão e "Versão atual" do changelog, "Melhoria" e tipo cliente no destinatário da proposta.
- "Novidade" continua `info`; se ficar parecida demais com "Melhoria", "Melhoria" passa a `neutral`.
- Fases concluídas na linha do tempo da OS ficam em `bg-action`. A fase atual segue com a cor do banco; o substituto quando não há cor passa de `#10b981` a `var(--action)`.

### 4. Componentes comuns (`components/ui/`)

Alinhados aos equivalentes oficiais em `project/components/`, mantendo as props atuais para não mexer em quem os usa.

- **Button:** borda de 1px, peso médio, hover um passo mais escuro, anel de foco, sem encolher ao clique. `danger` usa `danger-600`, com hover `danger-700`: o 500 com texto branco dá só 3,76:1.
- **Input, Select e campos soltos:** fundo `surface`, borda `borda-strong`, foco em `action`. Rótulo em caixa normal, 14px, peso médio, sem caixa alta.
- **Badge:** pílula com `tint-*` e `on-tint-*`.
- **Table, cartões e StatCard:** canto de 12px, borda de 1px, sem sombra.
- **Modal e Drawer:** canto de 12px no modal, sombra `xl`, fundo `--overlay`. A gaveta mantém a largura.
- **IconButton:** os oito tons atuais viram dois visuais: `excluir` em `danger` e os demais neutros, com hover em `action`. Isso inclui o `ok` (Reativar, Registrar contato, Marcar como Faturada), que é ação e não status. Os nomes de tom continuam aceitos. O ícone e o rótulo já dizem a ação.
- **Toggle, Pagination, Spinner, SearchBar, BotaoExportar:** mesmos tokens. A paginação já conta em frase.
- **RichText (Quill):** barra, borda e texto passam a usar os tokens nos dois temas, em `index.css`.
- Cantos de 16px (`rounded-2xl`) viram 12px. Textos de 10px e 11px sobem para 12px, exceto o rótulo de grupo do menu, que segue o HelpHS.

### 5. Menu lateral

```
OPERAÇÃO        Dashboard · Caixas · Ordens · Certificados
CLIENTES        Clientes · Empresas · Equipamentos · Cobrança
COMERCIAL       Propostas · Serviços · Produtos
ADMINISTRAÇÃO   Usuários · Cadastros · Logs de Integração
```

- A regra de quem vê cada item **não muda** (`adminOnly`, `visivel` e `ITENS_CONSULTA`). Grupo sem item visível some.
- 256px aberto, 72px recolhido. Recolhido, o rótulo do grupo vira um traço e o item mostra a dica nativa do navegador (a etiqueta flutuante de hoje é cortada pela borda do menu).
- Item ativo: fundo `action-tint`, texto `action`, barra de 2px à esquerda.
- Abaixo de 768px vira gaveta com fundo escurecido. Fecha ao navegar, ao clicar fora e com `Esc`.
- A lista de itens rola sozinha quando não cabe.
- Rodapé com versão (abre o changelog) e crédito, como hoje.
- Empresas ganha ícone próprio, de prédio: hoje repete o de Clientes.

### 6. Topo

- Esquerda: o botão do menu recolhe no computador e abre a gaveta no celular.
- Direita: iniciais, nome e função (`user.funcao`); no celular, só as iniciais.
- Menu do usuário: nome e e-mail, **Minha conta**, interruptor **Modo escuro**, **Sair**. O botão de tema solto sai do topo.
- Fecha ao clicar fora e com `Esc`.

### 7. Tema

O escuro continua padrão e a escolha salva em `gestorhs-theme` continua valendo. O script do `index.html` não muda de regra.

### 8. Login, consulta pública e dashboard

- Login e consulta pública usam os mesmos tokens e componentes, com a disposição atual. O logotipo da Microsoft mantém as cores oficiais dela.
- O `FotoLightbox` continua escuro com texto branco nos dois temas: é fundo de foto.
- Dashboard: sai o 👋, porque o padrão não usa emoji.

### 9. Proteção contra divergência

Um teste no Vitest varre `src/**/*.tsx` e `.ts` e reprova:
- os nomes antigos (`slate-*`, `background*`, `border-border`, `emerald`, `amber`, `sky`, `violet`, `teal`, `indigo`, `red`);
- `text-primary` e `bg-primary`, que são o degrau da marca e não o de ação;
- hexadecimal em `.tsx`.

Exceções ficam numa lista curta no próprio teste, cada uma com o motivo: logotipo da Microsoft, `FotoLightbox` e o cinza das fases sem cor.

### 10. Correções no design system oficial (aprovadas pelo Erick)

Alguns pares de texto e fundo do oficial ficam abaixo dos 4,5:1 que ele mesmo exige. O HelpHS já os corrigiu na própria cópia; o oficial não recebeu as correções.

| Token | Tema | Pior contraste hoje | Passa a |
|---|---|---|---|
| `--text-on-primary` sobre `--action` | escuro | 2,69:1 | `primary-900` |
| `--on-tint-warning` | claro | 4,13:1 | `#92400e` (novo `warning-800`) |
| `--on-tint-success` | claro | 4,39:1 | `#065f46` (novo `success-800`) |
| `--on-tint-danger` | escuro | 4,38:1 | `#fca5a5` (novo `danger-300`) |
| `--on-tint-info` | escuro | 4,40:1 | `#93c5fd` (novo `info-300`) |

**Proposta:** corrigir os cinco no oficial e só depois copiar os arquivos para cá, com a versão e os hashes novos no `ORIGEM.md`. Os outros sistemas não mudam até recopiarem.

**Sem o ok, ou com ok só para parte deles**, o que faltar é declarado no `index.css` do GestorHS, depois da cópia oficial e na mesma camada. O resultado na tela é o mesmo.

## Verificação

1. Testes, lint, `tsc` e build do frontend passando. Testes que olham classe mudam junto (`text-danger`, `border-danger`).
2. Testes novos: hash dos tokens, proteção contra cor antiga, menu (grupos, permissões por função, gaveta) e topo (nome, função, tema). Os testes atuais de permissão do menu continuam passando; o da função Consulta só muda se a ordem dos itens mudar.
3. Conferência visual local, nos dois temas e em largura de celular: login, dashboard, cada item do menu, detalhes de OS, caixa, cliente e equipamento, modal de proposta e consulta pública. Dados de teste ou só leitura: a máquina local aponta para o banco de produção, então **nada é gravado** nessa conferência. O Erick entra com a própria conta no navegador do app; as diferenças por função ficam nos testes do menu.
4. Contraste medido nos pares de texto e fundo dos componentes comuns: 4,5:1 ou mais.

## Entrega

- Commits na `main` local, em etapas: tokens, componentes, casca, telas, proteção, documentação. O **push é um só, no fim**: assim um deploy urgente de outra correção não publica a migração pela metade.
- **Um único deploy** do `erick_gestorhs-sistema`, pelo Easypanel, com o ok do Erick. Não há mudança de backend nem de banco. Para voltar atrás, publicar o commit anterior.
- `DESIGN_SYSTEM.md` é substituído por um guia curto do padrão atual, e o `CLAUDE.md` é ajustado.
- Changelog `v1.80.0`, com a mudança visível para a equipe.

## A cargo de quem implementa

- Forma do script de troca e ordem das telas.
- Ícone de prédio, no mesmo traço dos demais.
- Pequenos ajustes de espaçamento para bater com o HelpHS.
