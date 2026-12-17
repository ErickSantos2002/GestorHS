import type { Aparelho, CertItem, StatusCalibracao } from './api'

export const POR_PAGINA = 10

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
