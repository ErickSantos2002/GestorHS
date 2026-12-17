import type { Aparelho, CertItem, StatusCalibracao } from './api'

export const POR_PAGINA = 9
/** Multiplos de 3: a grade tem 3 colunas e a ultima linha nao fica quebrada. */
export const TAMANHOS_PAGINA = [9, 18, 36] as const

const ORDEM_STATUS: Record<StatusCalibracao, number> = { vencido: 0, vencendo: 1, em_dia: 2, sem_data: 3 }

/** Vencidos primeiro: e' o que o cliente precisa ver. Array.sort e' estavel. */
export function ordenarPorStatus(aparelhos: Aparelho[]): Aparelho[] {
  return [...aparelhos].sort((a, b) => (ORDEM_STATUS[a.status] ?? 9) - (ORDEM_STATUS[b.status] ?? 9))
}

export interface FiltroFrota {
  status: StatusCalibracao | null
  termo: string
}

export function filtrarFrota(aparelhos: Aparelho[], { status, termo }: FiltroFrota): Aparelho[] {
  const t = termo.trim().toLowerCase()
  return aparelhos.filter((a) => {
    if (status && a.status !== status) return false
    if (!t) return true
    return [a.serie, a.patrimonio].some((v) => (v ?? '').toLowerCase().includes(t))
  })
}

export function paginar<T>(itens: T[], pagina: number, tamanho = POR_PAGINA) {
  const paginas = Math.max(1, Math.ceil(itens.length / tamanho))
  const p = Math.min(Math.max(1, pagina), paginas)
  return { itens: itens.slice((p - 1) * tamanho, p * tamanho), total: itens.length, pagina: p, paginas }
}

/** A lista vem do mais novo para o mais antigo: o primeiro de cada tipo e' o vigente. */
export function separarCertificados(certs: CertItem[]): { recentes: CertItem[]; anteriores: CertItem[] } {
  const vistos = new Set<string>()
  const recentes: CertItem[] = []
  const anteriores: CertItem[] = []
  for (const c of certs) {
    if (vistos.has(c.tipo)) anteriores.push(c)
    else { vistos.add(c.tipo); recentes.push(c) }
  }
  return { recentes, anteriores }
}

/** Paginas a mostrar na navegacao: a primeira, a ultima e as vizinhas da atual,
 *  com reticencias nos buracos (buraco de uma pagina so mostra a pagina). */
export function paginasVisiveis(atual: number, total: number): (number | '…')[] {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1)
  const marcadas = [...new Set([1, atual - 1, atual, atual + 1, total])]
    .filter((p) => p >= 1 && p <= total)
    .sort((a, b) => a - b)
  const r: (number | '…')[] = []
  for (const p of marcadas) {
    const ant = r[r.length - 1]
    if (typeof ant === 'number' && p - ant === 2) r.push(ant + 1)
    else if (typeof ant === 'number' && p - ant > 2) r.push('…')
    r.push(p)
  }
  return r
}

/** O mesmo link assinado, pedindo download em vez de abrir na tela. */
export function comBaixar(url: string): string {
  return url + (url.includes('?') ? '&' : '?') + 'baixar=1'
}

/** Nome de catalogo comprido demais para o cartao -> o nome que o cliente reconhece.
 *  So muda a exibicao da consulta; o cadastro (e o certificado) continuam com o nome inteiro. */
const NOMES_CURTOS: Record<string, string> = {
  'módulo de calibração do bafômetro automatizado phoebus': 'Módulo de Calibração Phoebus',
}

export function nomeAparelho(descricao: string | null | undefined): string {
  if (!descricao) return 'Aparelho'
  return NOMES_CURTOS[descricao.trim().replace(/\s+/g, ' ').toLowerCase()] ?? descricao
}
