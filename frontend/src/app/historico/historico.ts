export type AcaoHistorico = 'criado' | 'alterado' | 'excluido' | 'unificado'

export interface RegistroHistorico {
  id: number
  acao: AcaoHistorico
  quando: string
  usuario_nome: string | null
  origem: string
  alteracoes: Record<string, [unknown, unknown]>
}

export const CAMPOS_ENDERECO = ['endereco', 'numero', 'complemento', 'bairro', 'municipio', 'estado', 'cep']

export const ROTULOS: Record<string, string> = {
  cliente: 'Matriz',
  nome: 'Nome',
  cgc: 'Documento',
  cpf: 'Documento',
  endereco: 'Endereço',
  numero: 'Número',
  complemento: 'Complemento',
  bairro: 'Bairro',
  municipio: 'Município',
  estado: 'UF',
  cep: 'CEP',
  contato: 'Contato',
  email: 'E-mail',
  telefones: 'Telefones',
  telefone: 'Telefone',
  celular: 'Celular',
  whatsapp: 'WhatsApp',
  whatsapp1: 'WhatsApp 1',
  whatsapp2: 'WhatsApp 2',
  insc_mun: 'Inscrição municipal',
  insc_est: 'Inscrição estadual',
  datcad: 'Data de cadastro',
  obs: 'Observações',
  imagem: 'Imagem',
  ativo: 'Ativo',
  grupo: 'Grupo',
}

export function rotuloCampo(campo: string): string {
  return ROTULOS[campo] ?? campo
}

function vazio(v: unknown): boolean {
  return v === null || v === undefined || String(v).trim() === ''
}

function txt(v: unknown): string {
  return vazio(v) ? '' : String(v).trim()
}

/** `Endereco, numero complemento - bairro, municipio/UF CEP 00000-000`, sem as partes vazias. */
export function linhaEndereco(e: Record<string, unknown>): string {
  const rua = [txt(e.endereco), [txt(e.numero), txt(e.complemento)].filter(Boolean).join(' ')]
    .filter(Boolean).join(', ')
  const cidade = [txt(e.municipio), txt(e.estado)].filter(Boolean).join('/')
  let s = rua
  if (txt(e.bairro)) s += (s ? ' - ' : '') + txt(e.bairro)
  if (cidade) s += (s ? ', ' : '') + cidade
  if (txt(e.cep)) s += (s ? ' ' : '') + 'CEP ' + txt(e.cep)
  return s || '—'
}

export type EnderecoRegistro = { antes: string | null; depois: string | null }

/**
 * Reconstroi o endereco antes/depois de cada registro andando do mais novo para o mais
 * antigo a partir do cadastro atual — assim funciona mesmo sem o registro `criado`.
 */
export function enderecosPorRegistro(
  atual: Record<string, unknown>,
  registros: RegistroHistorico[],
): Map<number, EnderecoRegistro> {
  const saida = new Map<number, EnderecoRegistro>()
  const estado: Record<string, unknown> = { ...atual }
  for (const r of registros) {
    if (r.acao === 'excluido') continue
    const campos = CAMPOS_ENDERECO.filter((c) => c in r.alteracoes)
    if (campos.length === 0) continue
    if (r.acao === 'alterado') {
      const depois = linhaEndereco(estado)
      for (const c of campos) estado[c] = r.alteracoes[c][0]
      saida.set(r.id, { antes: linhaEndereco(estado), depois })
    } else if (r.acao === 'criado') {
      saida.set(r.id, { antes: null, depois: linhaEndereco(estado) })
    } else {
      const antigo: Record<string, unknown> = {}
      for (const c of campos) antigo[c] = r.alteracoes[c][0]
      saida.set(r.id, { antes: linhaEndereco(antigo), depois: null })
    }
  }
  return saida
}

/** `quando` pode vir sem offset (SQLite): nesse caso e UTC. */
export function formatarQuando(iso: string): string {
  const comOffset = /(Z|[+-]\d{2}:?\d{2})$/.test(iso)
  const d = new Date(comOffset ? iso : iso + 'Z')
  if (Number.isNaN(d.getTime())) return iso
  const p = Object.fromEntries(
    new Intl.DateTimeFormat('pt-BR', {
      timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', year: 'numeric',
      hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
    }).formatToParts(d).map((x) => [x.type, x.value]),
  )
  return `${p.day}/${p.month}/${p.year} ${p.hour}:${p.minute}`
}

export function formatarValor(v: unknown): string {
  if (vazio(v)) return '—'
  if (typeof v === 'boolean') return v ? 'Sim' : 'Não'
  if (typeof v === 'object') {
    const o = v as { id?: unknown; nome?: unknown }
    if (o.nome !== undefined) return `${txt(o.nome) || '—'}${o.id !== undefined ? ` (#${o.id})` : ''}`
    return JSON.stringify(v)
  }
  return String(v)
}
