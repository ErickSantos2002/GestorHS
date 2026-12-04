// Faturar em outro CNPJ: a proposta continua com o destinatario (dono dos
// aparelhos), mas a nota sai no CNPJ de outro cadastro (Cliente ou Empresa).
// Regras puras do estado da secao no modal — o componente e' FaturamentoSecao.

import type { FaturamentoCopia, FaturamentoVinculo } from './api'

/** O que a secao mostra do cadastro escolhido (so leitura). */
export interface ResumoFaturamento {
  nome: string | null
  documento: string | null
  municipio: string | null
  estado: string | null
}

export interface EstadoFaturamento {
  /** Checkbox "Faturar em outro CNPJ". */
  ligado: boolean
  valor: FaturamentoVinculo | null
  copia: ResumoFaturamento | null
  /**
   * Proposta aberta com copia de faturamento mas sem a FK (cadastro apagado ou
   * unificado) e o usuario ainda nao mexeu na secao. Enquanto for verdade, o
   * campo NAO vai no payload: o PUT nao mexe no faturamento salvo. Fora da
   * edicao (criar/duplicar) isso nao vale — no POST chave ausente e' "sem
   * faturamento" —, entao ali a orfa bloqueia o salvar ate escolher ou desligar.
   */
  orfa: boolean
}

export const FATURAMENTO_DESLIGADO: EstadoFaturamento = { ligado: false, valor: null, copia: null, orfa: false }

export const MSG_ESCOLHA_FATURAMENTO = 'Escolha o cadastro de faturamento'
export const MSG_FATURAMENTO_PROPRIO = 'O faturamento não pode ser o próprio destinatário'

export function mesmoCadastro(a: FaturamentoVinculo | null, b: FaturamentoVinculo | null): boolean {
  return a != null && b != null && a.tipo === b.tipo && a.id === b.id
}

function resumoDaCopia(c: FaturamentoCopia): ResumoFaturamento {
  return { nome: c.nome, documento: c.documento, municipio: c.municipio, estado: c.estado }
}

/** Estado inicial a partir da proposta salva (edicao e duplicacao). */
export function estadoDaProposta(p: {
  faturamento?: FaturamentoCopia | null
  faturar_cliente?: number | null
  faturar_empresa?: number | null
}): EstadoFaturamento {
  if (p.faturamento == null) return FATURAMENTO_DESLIGADO
  const valor: FaturamentoVinculo | null = p.faturar_cliente != null
    ? { tipo: 'cliente', id: p.faturar_cliente }
    : p.faturar_empresa != null ? { tipo: 'empresa', id: p.faturar_empresa } : null
  return { ligado: true, valor, copia: resumoDaCopia(p.faturamento), orfa: valor == null }
}

/** Liga comeca sem escolha; desligar descarta a escolha. Os dois contam como toque. */
export function ligarFaturamento(ligado: boolean): EstadoFaturamento {
  return { ...FATURAMENTO_DESLIGADO, ligado }
}

/** Escolher (ou limpar, com `null`) o cadastro conta como toque: deixa de ser orfa. */
export function escolherFaturamento(valor: FaturamentoVinculo | null, resumo?: ResumoFaturamento): EstadoFaturamento {
  return { ligado: true, valor, copia: valor ? (resumo ?? null) : null, orfa: false }
}

/** Mensagem que bloqueia o salvar, ou null. */
export function problemaFaturamento(
  e: EstadoFaturamento, destinatario: FaturamentoVinculo | null, { editando }: { editando: boolean },
): string | null {
  if (!e.ligado) return null
  if (e.orfa) return editando ? null : MSG_ESCOLHA_FATURAMENTO
  if (e.valor == null) return MSG_ESCOLHA_FATURAMENTO
  if (mesmoCadastro(e.valor, destinatario)) return MSG_FATURAMENTO_PROPRIO
  return null
}

/** Pedaco do payload: `{}` (orfa sem toque), `{faturamento: null}` ou o vinculo. */
export function camposFaturamento(e: EstadoFaturamento): { faturamento?: FaturamentoVinculo | null } {
  if (e.orfa) return {}
  return { faturamento: e.ligado ? e.valor : null }
}
