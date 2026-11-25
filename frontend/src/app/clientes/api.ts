import { apiJson, apiFetch, ApiError, mensagemDeErro } from '../../lib/api'
import type { TinyStatus } from '../empresas/api'
import type { RegistroHistorico } from '../historico/historico'

export interface ClienteListItem {
  id: number
  nome: string | null
  cgc: string | null
  cpf: string | null
  municipio: string | null
  estado: string | null
  ativo: boolean
  tiny_id: number | null
  tiny_status: TinyStatus
  tiny_erro: string | null
}

export interface ClientesPage {
  items: ClienteListItem[]
  total: number
}

export interface Cliente {
  id: number
  grupo: number | null
  nome: string | null
  cgc: string | null
  cpf: string | null
  endereco: string | null
  numero: number | null
  complemento: string | null
  bairro: string | null
  municipio: string | null
  estado: string | null
  cep: string | null
  contato: string | null
  email: string | null
  telefones: string | null
  celular: string | null
  whatsapp: string | null
  whatsapp1: string | null
  whatsapp2: string | null
  insc_mun: string | null
  insc_est: string | null
  datcad: string | null
  obs: string | null
  ativo: boolean
  tiny_id: number | null
  tiny_status: TinyStatus
  tiny_erro: string | null
}

export interface ClientePayload {
  nome: string
  grupo: number | null
  cgc: string | null
  cpf: string | null
  endereco: string | null
  numero: number | null
  complemento: string | null
  bairro: string | null
  municipio: string | null
  estado: string | null
  cep: string | null
  contato: string | null
  email: string | null
  telefones: string | null
  celular: string | null
  whatsapp: string | null
  whatsapp1: string | null
  whatsapp2: string | null
  insc_mun: string | null
  insc_est: string | null
  obs: string | null
  ativo: boolean
}

export interface Funcionario {
  id: number
  cliente: number
  setor: number | null
  matricula: string | null
  centro: string | null
  nome: string | null
  email: string | null
  cargo: string | null
  admissao: string | null
  idade: number | null
  sexo: string | null
  estado: string | null
  cidade: string | null
  ativo: boolean
}

export interface FuncionarioPayload {
  nome: string
  matricula: string | null
  cargo: string | null
  setor: number | null
  email: string | null
  admissao: string | null
  ativo: boolean
}

async function apiVoid(path: string, options: RequestInit = {}): Promise<void> {
  const res = await apiFetch(path, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...(options.headers as Record<string, string>) },
  })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = (await res.json()) as { detail?: unknown }
      detail = mensagemDeErro(body.detail, detail)
    } catch {
      // sem corpo JSON
    }
    throw new ApiError(res.status, detail)
  }
}

export interface ListarParams {
  q?: string
  equipamento?: number
  offset?: number
  limit?: number
}

export const clientesApi = {
  historico: (id: number) => apiJson<RegistroHistorico[]>(`/clientes/${id}/historico`),
  listar: (params: ListarParams = {}): Promise<ClientesPage> => {
    const sp = new URLSearchParams()
    if (params.q) sp.set('q', params.q)
    if (params.equipamento != null) sp.set('equipamento', String(params.equipamento))
    sp.set('offset', String(params.offset ?? 0))
    sp.set('limit', String(params.limit ?? 25))
    return apiJson<ClientesPage>(`/clientes?${sp.toString()}`)
  },
  obter: (id: number): Promise<Cliente> => apiJson<Cliente>(`/clientes/${id}`),
  criar: (payload: ClientePayload): Promise<Cliente> => apiJson<Cliente>('/clientes', { method: 'POST', body: JSON.stringify(payload) }),
  atualizar: (id: number, payload: Partial<ClientePayload>): Promise<Cliente> =>
    apiJson<Cliente>(`/clientes/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  excluir: (id: number): Promise<void> => apiVoid(`/clientes/${id}`, { method: 'DELETE' }),
}

export const funcionariosApi = {
  listarPorCliente: (clienteId: number): Promise<Funcionario[]> => apiJson<Funcionario[]>(`/clientes/${clienteId}/funcionarios`),
  criar: (clienteId: number, payload: FuncionarioPayload): Promise<Funcionario> =>
    apiJson<Funcionario>(`/clientes/${clienteId}/funcionarios`, { method: 'POST', body: JSON.stringify(payload) }),
  atualizar: (id: number, payload: Partial<FuncionarioPayload>): Promise<Funcionario> =>
    apiJson<Funcionario>(`/funcionarios/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  excluir: (id: number): Promise<void> => apiVoid(`/funcionarios/${id}`, { method: 'DELETE' }),
}

export interface UsuarioPortal {
  id: number
  cliente: number
  login: string
  nome: string | null
  email: string | null
  precisa_redefinir_senha: boolean
}

export interface UsuarioPortalPayload {
  login: string
  nome: string | null
  email: string | null
  senha: string
}

export const usuariosPortalApi = {
  listarPorCliente: (clienteId: number): Promise<UsuarioPortal[]> =>
    apiJson<UsuarioPortal[]>(`/clientes/${clienteId}/usuarios-portal`),
  criar: (clienteId: number, payload: UsuarioPortalPayload): Promise<UsuarioPortal> =>
    apiJson<UsuarioPortal>(`/clientes/${clienteId}/usuarios-portal`, { method: 'POST', body: JSON.stringify(payload) }),
  atualizar: (id: number, payload: { login?: string; nome?: string | null; email?: string | null }): Promise<UsuarioPortal> =>
    apiJson<UsuarioPortal>(`/usuarios-portal/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  redefinirSenha: (id: number, novaSenha: string): Promise<void> =>
    apiVoid(`/usuarios-portal/${id}/redefinir-senha`, { method: 'POST', body: JSON.stringify({ nova_senha: novaSenha }) }),
  excluir: (id: number): Promise<void> => apiVoid(`/usuarios-portal/${id}`, { method: 'DELETE' }),
}
