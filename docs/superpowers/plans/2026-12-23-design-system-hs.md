# GestorHS no Design System da H&S — Plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** trocar o visual verde do GestorHS pelo Design System da Health & Safety, com menu e topo no desenho do HelpHS.

**Architecture:** os tokens oficiais são copiados sem alteração para `frontend/src/design-system/` e ligados ao Tailwind por um `@theme inline`. Os componentes comuns e a casca são refeitos sobre esses nomes; as telas são trocadas por script descartável mais revisão manual. Um teste de varredura impede a volta das cores antigas.

**Tech Stack:** React 19, TypeScript, Vite 8, Tailwind v4, Vitest, Testing Library.

**Spec:** `docs/superpowers/specs/2026-12-23-design-system-hs-design.md`

## Global Constraints

- Backend, banco, rotas, permissões, PDFs e cores das fases (`fase_cor`) não mudam. Nenhuma dependência nova.
- Commits na `main` local, em português sem acentos, uma linha, sem trailer: `tipo(escopo): descricao`. **Sem push até a Tarefa 8.**
- `frontend/src/design-system/styles.css` e `tokens/*` nunca são editados à mão.
- Azul é ação; verde só para status bom.
- Tinta (`bg-tint-*`, `bg-action-tint`) nunca recebe modificador de opacidade.
- Foco: `focus-visible:ring-2 focus-visible:ring-action`. Nada encolhe ao clique.
- Texto nunca abaixo de 12px, exceto o rótulo de grupo do menu (10px).
- Contraste mínimo de texto: 4,5:1 nos dois temas.
- Escuro é o tema padrão; a chave `gestorhs-theme` não muda.
- Na conferência local, **nada é gravado**: a API local aponta para o banco de produção.
- Comandos do frontend rodam em `frontend/`. Verificação completa: `npm test && npm run lint && npx tsc -b --noEmit && npm run build`.

## Review Focus

1. Abrir a gaveta no celular com o menu recolhido no computador: os itens aparecem com o nome, não só o ícone (Tarefa 4).
2. Gaveta fechada no celular: os links dela não recebem foco pelo Tab (Tarefa 4).
3. Usuário sem `nome` ou sem `funcao`: o topo mostra o e-mail e não deixa linha vazia nem "null" (Tarefa 4).
4. Link com aparência de botão: o hover não troca o texto para a cor de link nem sublinha (Tarefa 2, no CSS gerado).
5. Função sem nenhum item em um grupo: o título do grupo não aparece sozinho (Tarefa 4).

## Arquivos

| Arquivo | Papel |
|---|---|
| `frontend/src/design-system/` | cópia oficial e `ORIGEM.md` |
| `frontend/src/index.css` | ponte tokens → Tailwind, base e Quill |
| `frontend/src/test/design-system-origem.test.ts` | hash da cópia |
| `frontend/src/test/cores-do-padrao.test.ts` | trava contra cor antiga |
| `frontend/src/components/ui/*` | componentes comuns |
| `frontend/src/layout/navegacao.tsx` | grupos e regra de visibilidade do menu |
| `frontend/src/layout/{Sidebar,Topbar,MainLayout}.tsx` | casca |

---

### Task 1: Corrigir os cinco contrastes no design system oficial

O Erick aprovou esta alteração em 23/12/2026. Só `project/tokens/colors.css` muda.

**Files:** artefato `0c47de76-844c-4884-a7e3-8763b77e3ead`, arquivo `project/tokens/colors.css`

**Interfaces:**
- Produces: nova versão do artefato, com `--color-success-800`, `--color-warning-800`, `--color-danger-300`, `--color-info-300` e `--text-on-primary` no `.dark`.

- [ ] **Step 1:** `get_artifact` para a versão no ar e o valor de `read`. Se não for `1796832503-9346`, reler `colors.css` antes de seguir. Ler o `SKILL.md` do artefato.
- [ ] **Step 2:** `edit_version` com `path: project/tokens/colors.css` e estas trocas:

| Âncora (única no arquivo) | Fica |
|---|---|
| `--color-success-700: #047857;` | + linha `--color-success-800: #065f46;` |
| `--color-warning-700: #b45309;` | + linha `--color-warning-800: #92400e;` |
| `--color-danger-400: #f87171;` | precedida de `--color-danger-300: #fca5a5;` |
| `--color-info-400: #60a5fa;` | precedida de `--color-info-300: #93c5fd;` |
| `--on-tint-success: var(--color-success-700);` | `var(--color-success-800)` |
| `--on-tint-warning: var(--color-warning-700);` | `var(--color-warning-800)` |
| `--on-tint-danger: var(--color-danger-400);` | `var(--color-danger-300)` |
| `--on-tint-info: var(--color-info-400);` | `var(--color-info-300)` |
| `--action-hover: var(--color-primary-300);` | + linha `--text-on-primary: var(--color-primary-900);` |

- [ ] **Step 3:** reler o arquivo e conferir as nove trocas. Anotar a versão nova.

---

### Task 2: Tokens no projeto

**Files:**
- Create: `frontend/src/design-system/{styles.css,ORIGEM.md}`, `frontend/src/design-system/tokens/{base,colors,motion,shape,spacing,typography}.css`
- Create: `frontend/src/test/design-system-origem.test.ts`
- Modify: `.gitattributes`, `frontend/src/index.css`

**Interfaces:**
- Produces: as classes da tabela do Step 5.

- [ ] **Step 1:** `npm ci` e a verificação completa, para registrar a linha de base. Falha que já exista é anotada antes de mudar algo.
- [ ] **Step 2:** acrescentar ao `.gitattributes`: `frontend/src/design-system/** text eol=lf`.
- [ ] **Step 3: teste que falha.** Portar `HS.OS/frontend/src/test/design-system-origem.test.ts`: o `ORIGEM.md` lista exatamente os sete arquivos, e o SHA-256 de cada um bate. Se o `tsc` reclamar dos módulos do Node, usar `/// <reference types="node" />` no próprio teste. Rodar e ver falhar por falta do `ORIGEM.md`.
- [ ] **Step 4:** copiar os sete arquivos do artefato na versão da Tarefa 1 (`read_file` com `paths`, copiando bytes). `ORIGEM.md` no formato do HS.OS: slug, versão, data, regra de não editar e tabela `| arquivo | sha256 |`. Rodar o teste: passa.
- [ ] **Step 5: `index.css`.** Remover a DM Sans, o `@theme` verde, o `.dark`, a inversão de `text-slate-*`, a rolagem própria e o `.glow-primary`. Ordem: `@import "tailwindcss"`, depois `@import "./design-system/styles.css" layer(base)`. Declarar `@custom-variant dark (&:where(.dark, .dark *))` e manter `#root`. No `@theme inline`:

| Variável | Valor |
|---|---|
| `--color-surface-base`, `-surface`, `-surface-elevated` | `--bg-base`, `--surface`, `--surface-elevated` |
| `--color-borda`, `-borda-muted`, `-borda-strong` | `--border-color`, `--border-muted`, `--border-strong` |
| `--color-conteudo`, `-heading`, `-muted`, `-link`, `-link-hover` | `--text-body`, `--text-heading`, `--text-muted`, `--text-link`, `--text-link-hover` |
| `--color-action`, `-action-hover`, `-action-tint`, `-action-tint-border` | tokens de mesmo nome |
| `--color-on-primary` | `--text-on-primary` |
| `--color-tint-*` e `--color-on-tint-*` | `primary`, `success`, `danger`, `warning`, `info`, `neutral` |
| `--color-overlay` | `--overlay` |
| `--font-sans`, `--font-mono`, `--radius-*`, `--shadow-*` | vêm dos tokens oficiais, de mesmo nome |

  As bordas de significado (`border-danger/30`) usam `--color-danger`, `-success`, `-warning` e `-info`, que o oficial já define.
- [ ] **Step 6:** em `@layer base`, depois do import: `a:hover { color: inherit; text-decoration: inherit; }`.
- [ ] **Step 7: conferir o CSS gerado.** `npm run build` e, em `dist/assets/*.css`, confirmar: (a) a Plus Jakarta Sans é carregada por um `@import` válido no topo; (b) as regras `a`, `a:hover` e `h1–h4` do oficial estão dentro de `@layer base`; (c) `:root` e `.dark` trazem `--bg-base`. Se (a) falhar, carregar a mesma URL por `<link rel="stylesheet">` no `index.html`.
- [ ] **Step 8:** commit `feat(ui): tokens do design system da health safety`. As telas ficam sem cor até a Tarefa 5; é esperado, e nada é publicado.

---

### Task 3: Componentes comuns

**Files:**
- Modify: todos os de `frontend/src/components/ui/` que têm cor; `frontend/src/index.css` (Quill)
- Test: `components/ui/Badge.test.tsx`, `components/ui/Button.test.tsx` (novos), `IconButton.test.tsx`, `Modal.test.tsx`

**Interfaces:**
- Consumes: classes da Tarefa 2.
- Produces: `type Tone = 'primary' | 'success' | 'danger' | 'warning' | 'info' | 'neutral'`, exportado de `Badge.tsx`. As demais props não mudam.

- [ ] **Step 1: testes que falham.**

```tsx
it('success usa a tinta verde e o texto que faz par com ela', () => {
  render(<Badge tone="success">Em dia</Badge>)
  expect(screen.getByText('Em dia')).toHaveClass('bg-tint-success', 'text-on-tint-success')
})
it('primario usa a cor de acao e nao encolhe ao clicar', () => {
  render(<Button>Salvar</Button>)
  const b = screen.getByRole('button', { name: 'Salvar' })
  expect(b).toHaveClass('bg-action', 'text-on-primary', 'hover:bg-action-hover')
  expect(b.className).not.toContain('active:scale')
})
it('ok e neutro; so excluir e vermelho', () => {
  render(<>
    <IconButton tone="ok" label="Reativar" onClick={() => {}}><i /></IconButton>
    <IconButton tone="excluir" label="Excluir" onClick={() => {}}><i /></IconButton>
  </>)
  expect(screen.getByLabelText('Reativar')).toHaveClass('text-conteudo-muted', 'hover:text-action')
  expect(screen.getByLabelText('Excluir')).toHaveClass('text-on-tint-danger')
})
```

- [ ] **Step 2:** rodar os três arquivos e ver falhar.
- [ ] **Step 3:** aplicar:

| Componente | Classes que definem o visual |
|---|---|
| Button (base) | `rounded-lg border font-medium transition-colors disabled:opacity-50` + foco |
| Button primary | `bg-action text-on-primary border-action hover:bg-action-hover hover:border-action-hover` |
| Button secondary | `bg-surface text-conteudo border-borda hover:bg-surface-elevated` |
| Button danger | `bg-danger-600 text-white border-danger-600 hover:bg-danger-700` (expor `--color-danger-600` e `-700` na ponte) |
| Button ghost | `border-transparent text-conteudo-muted hover:bg-surface-elevated hover:text-conteudo-heading` |
| Badge | `border px-2.5 py-0.5 font-medium whitespace-nowrap`, `bg-tint-X text-on-tint-X border-X/30`; neutro com `border-borda` |
| Input, Select | `bg-surface border-borda-strong text-conteudo placeholder:text-conteudo-muted`; rótulo `text-sm font-medium text-conteudo`, sem `uppercase` |
| Table | `rounded-xl border-borda bg-surface`, sem sombra; `th` em `text-conteudo-muted`; mantém o espaçamento atual |
| StatCard | `rounded-xl`, sem sombra |
| Modal | `rounded-xl shadow-xl bg-surface`; fundo `bg-overlay backdrop-blur-sm` |
| Drawer | `bg-surface border-borda shadow-xl`; fundo `bg-overlay` |
| IconButton | excluir: `text-on-tint-danger bg-tint-danger border-danger/30`; demais: `text-conteudo-muted bg-surface border-borda hover:text-action hover:border-action` |
| Toggle | ligado `bg-action`; desligado `bg-borda-strong` |
| Pagination | página atual `bg-action text-on-primary` |
| Spinner | `text-action` |

- [ ] **Step 4:** em `index.css`, tokens para `.ql-toolbar`, `.ql-container`, `.ql-editor`, `.ql-picker-options`, `.ql-stroke`, `.ql-fill` e `.ql-editor.ql-blank::before`: fundo `--surface`, borda `--border-strong`, texto `--text-body`, ícone `--text-muted`, ativo `--action`.
- [ ] **Step 5:** `npx vitest run src/components` passa. Commit `feat(ui): componentes comuns no padrao da health safety`.

---

### Task 4: Menu lateral e topo

**Files:**
- Create: `frontend/src/layout/navegacao.tsx`, `frontend/src/layout/Topbar.test.tsx`, `frontend/src/layout/MainLayout.test.tsx`
- Modify: `frontend/src/layout/{Sidebar,Topbar,MainLayout}.tsx`, `Sidebar.test.tsx`, `components/ui/icons.tsx` (novo `IconEmpresas`, prédio, mesmo traço)

**Interfaces:**
- Produces:
  - `interface GrupoNav { rotulo: string; itens: NavItem[] }`
  - `gruposVisiveis(user: User | null): GrupoNav[]`, que já descarta grupo vazio
  - `Sidebar({ collapsed, mobileOpen = false, onMobileClose = () => {} })`
  - `Topbar({ dark, onToggleTheme, onToggleSidebar })`, com as mesmas props de hoje

- [ ] **Step 1: testes que falham.** Em `Sidebar.test.tsx`, sem mudar os seis atuais:

```tsx
it('Administrador ve os quatro grupos, na ordem', () => {
  // mockUser = Administrador
  expect(gruposVisiveis(mockUser).map((g) => [g.rotulo, g.itens.map((i) => i.label)])).toEqual([
    ['Operação', ['Dashboard', 'Caixas', 'Ordens', 'Certificados']],
    ['Clientes', ['Clientes', 'Empresas', 'Equipamentos', 'Cobrança']],
    ['Comercial', ['Propostas', 'Serviços', 'Produtos']],
    ['Administração', ['Usuários', 'Cadastros', 'Logs de Integração']],
  ])
})
it('grupo sem item visivel some', () => {
  // mockUser = Consulta
  expect(gruposVisiveis(mockUser).map((g) => g.rotulo)).toEqual(['Operação', 'Clientes', 'Comercial'])
})
```

  Em `MainLayout.test.tsx`, com `matchMedia` simulando celular:
  - recolher no computador, passar para celular e abrir o menu: "Ordens" aparece escrito no link;
  - `Escape`, clique no fundo (`aria-label="Fechar menu"`) e clique num item fecham a gaveta;
  - gaveta fechada: o `<aside>` tem as classes `invisible` e `md:visible`.

  Em `Topbar.test.tsx`:
  - mostra "Erick" e "Administrador";
  - com `nome: null`, mostra o e-mail; com `funcao: null`, `queryByText('null')` é nulo e a linha da função não existe;
  - o menu do usuário tem "Minha conta", o interruptor "Modo escuro" e "Sair"; o interruptor chama `onToggleTheme`; `Escape` fecha.
- [ ] **Step 2:** rodar `npx vitest run src/layout` e ver falhar.
- [ ] **Step 3: `navegacao.tsx`.** Mover `NAV_ITEMS`, `ITENS_CONSULTA` e o filtro atual **sem mudar a regra**, agora por grupo.
- [ ] **Step 4: Sidebar.** Medidas e classes do HelpHS: `bg-surface border-r border-borda`; `md:w-64` ou `md:w-[72px]`; gaveta `fixed inset-y-0 left-0 z-40 w-64`, com `-translate-x-full invisible` fechada e `md:static md:translate-x-0 md:visible`; fundo `bg-overlay md:hidden`. Cada grupo é `role="group"` com `aria-label`; o rótulo visível é `aria-hidden`, `text-[10px] uppercase tracking-widest text-conteudo-muted`, e vira traço quando recolhido. Item ativo: `bg-action-tint text-action border-l-2 border-action`. Só o `nav` rola. Recolhido, a dica é o `title` nativo com `aria-label`: a etiqueta flutuante atual é cortada pelo `overflow-hidden` e sai. O `ChangelogModal` continua fora do `<aside>`.
- [ ] **Step 5: MainLayout.** Estado `mobileOpen`; passa `collapsed={collapsed && !mobileOpen}`. O botão do topo abre a gaveta quando `matchMedia('(min-width: 768px)')` é falso e recolhe o menu nos demais casos; sem `matchMedia`, trata como computador.
- [ ] **Step 6: Topbar.** `bg-surface border-b border-borda`. Iniciais em `bg-action text-on-primary`, sem degradê. Nome e função em `hidden md:block`. Menu com nome e e-mail, Minha conta, `Toggle` com `label="Modo escuro"` e Sair.
- [ ] **Step 7:** `npx vitest run src/layout` passa. Commit `feat(ui): menu em grupos, gaveta no celular e topo com nome e funcao`.

---

### Task 5: Status verdes

Vem antes da troca em massa, enquanto `primary` ainda marca os lugares.

**Files:** os da lista abaixo e os testes que fixam `tone: 'primary'`.

**Interfaces:** Consumes `tone="success"` (Tarefa 3).

- [ ] **Step 1: mudar os testes primeiro.** `em_dia` passa a `tone: 'success'` em `ClienteEquipamentosTab.test.tsx:12`, `FrotaPage.test.tsx:12` e `FrotaPage.modelo.test.tsx:14`; `garantiaBadge` espera `'success'` em `api.garantia.test.ts:7`. Acrescentar em `frota/api.test.ts`: `expect(STATUS_CALIBRACAO.em_dia.tone).toBe('success')`. Rodar: os dois últimos falham.
- [ ] **Step 2:** passar a `success`, ajustando os tipos:
  - `acesso/UsuariosPage.tsx:115`, `cadastros/EquipamentosPanel.tsx:96`, `catalogo/CatalogoProdutosPage.tsx:99`, `catalogo/CatalogoServicosPage.tsx:97`, `certificados/ServicosManutencaoTab.tsx:124`, `clientes/ClientesPage.tsx:107`, `empresas/EmpresasPage.tsx:134`: Ativo/Ativa
  - `caixas/PropostaCaixaCard.tsx:139`, `propostas/PropostasPage.tsx:218`: Faturada
  - `frota/api.ts:8`, `consulta/ConsultaPage.tsx:25`: Em dia
  - `integracao/api.ts:63`, `integracao/LogsIntegracaoPage.tsx:58`: sucesso e ativo
  - `ordens/api.ts:144`, `ordens/OrdemDetailPage.tsx:345`: garantia
  - `pages/MinhaContaPage.tsx:56`: `bg-tint-success border-success/30 text-on-tint-success`
- [ ] **Step 3:** ficam em `primary`: Administrador, Calibração, versão e "Versão atual", Melhoria, tipo cliente do destinatário.
- [ ] **Step 4:** `npm test` passa. Commit `feat(ui): status bom em verde separado da cor de acao`.

---

### Task 6: Telas

**Files:**
- Create: `frontend/src/test/cores-do-padrao.test.ts`
- Modify: todos os `.tsx` de `src/app` e `src/consulta` com cor antiga; testes que olham classe

**Interfaces:** Consumes as classes da Tarefa 2.

- [ ] **Step 1: a trava, que falha.** Lê `src/**/*.{ts,tsx}` com `import.meta.glob(..., { query: '?raw', import: 'default', eager: true })`, fora `*.test.*`, e lista `arquivo:linha: trecho`. Reprova, em qualquer variante (`hover:`, `focus:`, `dark:`):

```ts
const PROIBIDO = [
  /\b(?:text|bg|border|ring|divide|from|to|via|placeholder|fill|stroke|accent)-(?:slate|gray|zinc|emerald|green|amber|yellow|sky|blue|violet|teal|indigo|red)-\d{2,3}\b/,
  /\b(?:bg|to|from)-background\b/, /\b(?:border|divide|bg)-border\b/,
  /\b(?:text|bg|border|ring|accent|from|to)-primary\b/,
  /\btext-(?:danger|warning|info|success)\b/,
  /\bbg-(?:danger|warning|info|success)\/\d+/,
  /\b(?:bg-tint-[a-z]+|bg-action-tint)\/\d+/,
  /\bactive:scale-/, /\brounded-2xl\b/, /\btext-\[(?:9|10|11)px\]/, /\bdark:[a-z]/, // com espaco e a prop `dark: boolean`, que pode
  /#[0-9a-fA-F]{6}\b/,
]
```

  Exceções, por arquivo e trecho, com o motivo: `LoginPage.tsx`, as quatro cores do logotipo da Microsoft; `DashboardPage.tsx`, `#6b7280` de fase sem cor; `FotoLightbox.tsx`, `text-slate-300` sobre foto; `Sidebar.tsx`, `text-[10px]` do rótulo de grupo. Um segundo teste confirma que a trava acusa `'text-slate-100'` e aceita `'text-conteudo-heading'`.
- [ ] **Step 2:** rodar e guardar a contagem inicial.
- [ ] **Step 3: troca automática.** Script no scratchpad, fora do repositório, sobre `src/app` e `src/consulta`, preservando variantes:

| De | Para |
|---|---|
| `bg-background-surface`, `bg-background-sidebar` | `bg-surface` |
| `bg-background-elevated` (com ou sem `/40`, `/50`) | `bg-surface-elevated` |
| `bg-background` (com ou sem `/40`) | `bg-surface-base` |
| `border-border`, `divide-border`, `bg-border` | `border-borda`, `divide-borda`, `bg-borda` |
| `text-slate-100` | `text-conteudo-heading` |
| `text-slate-200`, `text-slate-300` | `text-conteudo` |
| `text-slate-400`, `-500`, `-600` | `text-conteudo-muted` |
| `placeholder-slate-500` | `placeholder:text-conteudo-muted` |
| `bg-primary`…`text-white` na mesma classe | `bg-action`…`text-on-primary` |
| `hover:bg-primary-600` | `hover:bg-action-hover` |
| `text-danger`, `text-warning`, `text-info` | `text-on-tint-danger`, `-warning`, `-info` |
| `bg-danger/N`, `bg-warning/N`, `bg-info/N` | `bg-tint-danger`, `-warning`, `-info` |
| `focus:outline-none focus:ring-2 focus:ring-primary*` | `focus:outline-none focus-visible:ring-2 focus-visible:ring-action` |
| `accent-primary` | `accent-action` |
| `rounded-2xl` | `rounded-xl` |
| `text-[10px]`, `text-[11px]` | `text-xs` |
| `active:scale-*` | removido |

- [ ] **Step 4: revisão manual do que sobrar na trava.**
  - `text-primary` com `hover:underline` ou dentro de `Link`: `text-conteudo-link`. Nos demais: `text-action`.
  - Aba, filtro ou opção ativa (`bg-primary/15 text-primary`): `bg-action-tint text-action`. Selo `rounded-full`: `bg-tint-primary text-on-tint-primary border-action-tint-border`.
  - Quadro de seleção (`EmitidosTab`, `TransferirModal`, `PropostaModal:931`, `HistoricoCadastro`): `bg-action-tint border-action-tint-border`.
  - Campo de formulário escrito na tela: `bg-surface border-borda-strong`, igual ao `Input`.
  - `emerald` e `amber` (`CaixaDetailPage:394`, `OrdensPage:122`, `PropostaCaixaCard:123-128`, `ConfiguracoesTab`, `PainelCalculoCertificado`, `ConsultaPage:23-26`): `tint` e `on-tint` de `success` e `warning`. `red`: `danger`. O selo violeta de `OrdensPage:128`: `tint-neutral`.
  - Em `ConfiguracoesTab:296`, `:323` e `:329` são ações: `text-conteudo-link`, `text-conteudo-link` e `text-on-tint-danger`.
  - `OrdemDetailPage:69`: `'#10b981'` vira `'var(--action)'`; `:77`, fase concluída: `bg-action text-on-primary`.
  - `ConsultaPage:59`: `border-borda-strong bg-surface text-conteudo hover:bg-surface-elevated`.
  - `DashboardPage:36`: sai o 👋.
- [ ] **Step 5:** ajustar os testes que olham classe: `DadosEmpresaForm.test.tsx:74` segue com `border-danger`; `ClienteEquipamentosTab.test.tsx:103` e `FrotaPage.test.tsx:66` passam a negar `text-on-tint-danger`, senão deixam de provar algo.
- [ ] **Step 6:** verificação completa passa e a trava dá zero fora das exceções. Reler o `git diff` inteiro das telas atrás de troca sem sentido. Commits: `feat(ui): telas no design system da health safety` e `test(ui): trava contra cor fora do padrao`.

---

### Task 7: Conferência visual

- [ ] **Step 1:** subir a API local (`uvicorn app.main:app`) com `JOB_VENCENDO_ATIVO` e `JOB_TINY_ATIVO` forçados a `false` no ambiente do processo, e o frontend com `npm run dev`. O Erick entra com a conta dele no navegador do app.
- [ ] **Step 2:** nos temas escuro e claro, a 1280px e a 375px, só navegando: login, dashboard, cada item do menu, detalhe de OS, caixa, cliente e equipamento, modal de proposta aberto e cancelado, changelog e consulta pública. Procurar texto ilegível, verde em ação, azul em status, texto cortado e rolagem lateral.
- [ ] **Step 3:** medir pelo navegador o contraste calculado dos pares de Button, Badge, Input, Table, item de menu ativo e link, nos dois temas: 4,5:1 ou mais.
- [ ] **Step 4:** corrigir, repetir a verificação completa e fazer commit `fix(ui): ajustes da conferencia visual`.
- [ ] **Step 5:** mostrar as telas ao Erick e esperar o ok.

---

### Task 8: Documentação e entrega

**Files:** `DESIGN_SYSTEM.md`, `CLAUDE.md`, `docs/ROADMAP.md` (linhas 19 e 62), `frontend/src/app/changelog/data.ts`

- [ ] **Step 1:** `DESIGN_SYSTEM.md` vira um guia curto: origem dos tokens e como recopiar, tabela de classes, azul é ação e verde é status, componentes, menu, trava e suas exceções. O `CLAUDE.md` passa a citar `src/design-system/`, a proibição de editar a cópia e a trava. O `ROADMAP.md` deixa de citar "tokens emerald, DM Sans". Commit `docs: guia do design system da health safety`.
- [ ] **Step 2:** changelog `1.80.0`, com a data do deploy:
  - melhoria: "Visual novo, no mesmo padrão dos outros sistemas da Health & Safety: azul da marca, fonte nova e temas claro e escuro revisados."
  - melhoria: "Menu lateral organizado em Operação, Clientes, Comercial e Administração. No celular, ele abre por cima da tela."
  - melhoria: "Topo com seu nome e função; o modo escuro agora fica no menu do usuário."

  Commit `docs(changelog): v1.80.0 — visual no padrao da health safety`.
- [ ] **Step 3:** verificação completa, revisão final do conjunto e push único.
- [ ] **Step 4:** **com o ok do Erick**, deploy só do `erick_gestorhs-sistema`. Conferir em produção login e consulta pública nos dois temas, console sem erro e a versão 1.80.0 no menu. Para voltar atrás: publicar o commit anterior.
