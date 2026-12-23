# Design system do GestorHS

O GestorHS usa o **Health & Safety Design System**, o mesmo do HS.OS e do HelpHS. A fonte oficial é o artefato do Claude Design citado em [ORIGEM.md](frontend/src/design-system/ORIGEM.md).

## Onde está cada coisa

| Arquivo | Papel |
|---|---|
| `frontend/src/design-system/` | cópia fiel dos tokens oficiais. **Não se edita aqui.** |
| `frontend/src/index.css` | liga os tokens ao Tailwind e veste o editor de texto (Quill) |
| `frontend/src/components/ui/` | componentes comuns |
| `frontend/src/layout/` | menu (`navegacao.tsx`, `Sidebar.tsx`), topo e moldura |
| `frontend/src/test/design-system-origem.test.ts` | reprova a cópia se um byte mudar |
| `frontend/src/test/cores-do-padrao.test.ts` | reprova cor fora do padrão nas telas |

## Mudar um token

1. Altere no design system oficial.
2. Copie os arquivos de novo para `frontend/src/design-system/`, sem editar.
3. Atualize a versão e os SHA-256 no `ORIGEM.md`.
4. Token novo que vira classe entra no `@theme inline` do `index.css`. Arquivo de token novo ganha um `@import` ali: o Tailwind não segue os `@import url()` do `styles.css`.

A fonte Plus Jakarta Sans é carregada também por `<link>` no `index.html`, porque no modo dev o `@import` do oficial é ignorado.

## Classes

| Uso | Classe |
|---|---|
| Fundo da página, cartão, faixa elevada | `bg-surface-base`, `bg-surface`, `bg-surface-elevated` |
| Borda comum e de campo | `border-borda`, `border-borda-strong` |
| Título, texto, texto secundário | `text-conteudo-heading`, `text-conteudo`, `text-conteudo-muted` |
| Link | `text-conteudo-link hover:underline` |
| Botão primário | `bg-action text-on-primary hover:bg-action-hover` |
| Item ou aba ativa | `bg-action-tint text-action` |
| Selo | `bg-tint-X text-on-tint-X border-X/30` |
| Mensagem de erro | `bg-tint-danger text-on-tint-danger border-danger/20` |
| Fundo atrás de janela | `bg-overlay` |

`X` é `primary`, `success`, `danger`, `warning`, `info` ou `neutral`.

## Regras

- **Azul é ação, verde é status bom.** Botão, link e item ativo são azuis. Em dia, Ativo, Faturada e garantia são verdes (`tone="success"`).
- `primary` em selo é categoria: Administrador, Calibração, versão.
- Ícones de ação em tabela são neutros. Só excluir é vermelho.
- Texto sobre `bg-action` é sempre `text-on-primary`: no escuro ele é azul-marinho, porque branco não dá contraste.
- `bg-tint-*` e `bg-action-tint` não levam opacidade (`/10`).
- A cor da fase vem do banco e pinta ponto ou borda, nunca texto.
- Texto nunca abaixo de 12px, exceto o rótulo de grupo do menu.
- Contraste mínimo de 4,5:1 nos dois temas. Escuro é o padrão.
- Foco: `focus:outline-none focus-visible:ring-2 focus-visible:ring-action`.

## Exceções da trava

Ficam listadas, com o motivo, em `cores-do-padrao.test.ts`: logotipo da Microsoft no login, fase sem cor no dashboard, texto sobre foto e rótulo de grupo do menu.
