# Consulta pública — paginação e filtros Implementation Plan

> Execução: nativa (mudança pequena, um módulo + uma tela).

**Goal:** paginar, filtrar e ordenar a frota na consulta pública; encurtar o cartão.
**Spec:** docs/superpowers/specs/2026-12-17-consulta-paginacao-design.md

## Global Constraints
- 10 aparelhos por página; ordem vencido, vencendo, em_dia, sem_data.
- Filtro/página fora da URL; mudar filtro volta à página 1; nova busca zera.

### Task 1: `frontend/src/consulta/frota.ts` (puro) + `frota.test.ts`
- `ordenarPorStatus(aparelhos: Aparelho[]): Aparelho[]` — estável.
- `filtrarFrota(aparelhos, { status: StatusCalibracao | null, termo: string }): Aparelho[]` — termo
  casa série ou patrimônio, contém, case-insensitive, ignora espaços nas pontas.
- `paginar<T>(itens: T[], pagina: number, tamanho = 10): { itens: T[]; total: number; pagina: number; paginas: number }` — página fora do intervalo é ajustada.
- `separarCertificados(certs: CertItem[]): { recentes: CertItem[]; anteriores: CertItem[] }` — o
  primeiro de cada tipo (lista já vem do mais novo) vai em `recentes`, na ordem original.
- Testes de cada função, inclusive página além do fim e lista vazia.

### Task 2: `ConsultaPage.tsx` + testes
- Badges do resumo como botões (`aria-pressed`), campo de filtro, paginação "Anterior/Próxima"
  com "X–Y de N", rolar para o topo da lista ao trocar, "Ver anteriores (N)" por cartão.
- Testes: 12 aparelhos → 10 na página 1 e 2 na 2; clicar "Vencido" filtra e volta à página 1;
  filtro por série; vencido aparece primeiro; certificado antigo escondido até "Ver anteriores".
- Verificação: `npm run lint && npx tsc -b --noEmit && npm run build` e `npm test`.
- Changelog v1.75.0.

### Task 3: visual aprovado
- `frota.ts`: `POR_PAGINA = 9`, `TAMANHOS_PAGINA = [9, 18, 36]`,
  `paginasVisiveis(atual: number, total: number): (number | '…')[]` — sempre 1 e a última,
  vizinhas da atual, reticências nos buracos; até 7 páginas lista todas.
- `ConsultaPage.tsx`: faixa com logo (`src/assets/logo.png`) + título + busca; blocos de KPI
  (`aria-label` "Vencido: N", `aria-pressed`); grade `sm:2 lg:3`; paginação numerada
  (`aria-label` "Página anterior"/"Próxima página"/"Página N", `aria-current`) e seletor
  "por página"; `max-w-6xl`.
- Testes atualizados para 9 por página e os novos rótulos; changelog v1.76.0.
