import { apiUrl, mensagemDeErro } from '../lib/api'

export type StatusCalibracao = 'em_dia' | 'vencendo' | 'vencido' | 'sem_data'

export interface CertItem {
  tipo: 'calibracao' | 'manutencao' | 'venda' | string
  data: string | null
  numero: string | null
  url: string | null
}

export interface Aparelho {
  id: number
  descricao: string | null
  serie: string | null
  patrimonio: string | null
  ult_calibragem: string | null
  prox_calibragem: string | null
  status: StatusCalibracao
  certificados: CertItem[]
}

export interface ConsultaCnpj {
  nome: string | null
  cnpj: string
  resumo: Record<StatusCalibracao, number>
  aparelhos: Aparelho[]
}

export interface CertGeral {
  id: number
  nome: string
  data: string | null
  url: string | null
}

/** Endpoints publicos: sem token, sem refresh — por isso fetch puro e nao apiFetch. */
async function get<T>(path: string): Promise<T> {
  const res = await fetch(apiUrl(path))
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new Error(mensagemDeErro(body?.detail, 'Não foi possível consultar agora. Tente novamente.'))
  }
  return (await res.json()) as T
}

export const soDigitos = (v: string) => v.replace(/\D/g, '')

export function mascararCnpj(v: string): string {
  const d = soDigitos(v).slice(0, 14)
  if (d.length > 11) return d.replace(/^(\d{2})(\d{3})(\d{3})(\d{0,4})(\d{0,2}).*/, (_, a, b, c, e, f) =>
    `${a}.${b}.${c}/${e}${f ? '-' + f : ''}`)
  if (d.length > 8) return d.replace(/^(\d{2})(\d{3})(\d{0,3}).*/, '$1.$2.$3')
  if (d.length > 5) return d.replace(/^(\d{2})(\d{0,3}).*/, '$1.$2')
  return d
}

export const consultaApi = {
  cnpj: (doc: string) => get<ConsultaCnpj>(`/publico/consulta/cnpj/${soDigitos(doc)}`),
  serie: (s: string) => get<{ aparelhos: Aparelho[] }>(`/publico/consulta/serie/${encodeURIComponent(s.trim())}`),
  gerais: () => get<CertGeral[]>('/publico/consulta/gerais'),
}
