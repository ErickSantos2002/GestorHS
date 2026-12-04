import { useState, type ReactNode } from 'react'
import { Button } from '../../components/ui/Button'
import { formatarDocumento } from '../../lib/documento'
import type { DestinatarioResultado } from '../empresas/api'
import type { FaturamentoVinculo } from './api'
import { DestinatarioBusca } from './DestinatarioBusca'
import { MSG_FATURAMENTO_PROPRIO, mesmoCadastro, type ResumoFaturamento } from './faturamento'

const MSG_ORFA = 'O cadastro de faturamento não existe mais — escolha outro ou desligue'

function Resumo({ copia, children }: { copia: ResumoFaturamento; children?: ReactNode }) {
  const cidade = copia.municipio ? `${copia.municipio}/${copia.estado ?? ''}` : null
  return (
    <div className="flex items-start justify-between gap-3 rounded-lg border border-border bg-background-elevated/40 px-4 py-3">
      <div className="min-w-0">
        <p className="truncate font-semibold text-slate-100">{copia.nome ?? 'Sem nome'}</p>
        <p className="text-xs text-slate-500">
          {[copia.documento ? formatarDocumento(copia.documento) : null, cidade].filter(Boolean).join(' · ')}
        </p>
      </div>
      {children}
    </div>
  )
}

/**
 * "Faturar em outro CNPJ": a nota sai no CNPJ de outro cadastro (Cliente ou
 * Empresa), sem trocar o destinatario. Estado e regras de payload/validacao em
 * ./faturamento.ts — aqui so a tela.
 */
export function FaturamentoSecao({ ligado, valor, copia, orfa, destinatario, onLigar, onChange }: {
  ligado: boolean
  valor: FaturamentoVinculo | null
  /** Resumo do cadastro escolhido (ou da copia congelada, se orfa). */
  copia: ResumoFaturamento | null
  /** Tem copia, mas o cadastro sumiu (FK nula). */
  orfa: boolean
  /** Destinatario atual — nao pode ser escolhido como faturamento. */
  destinatario: FaturamentoVinculo | null
  onLigar: (ligado: boolean) => void
  onChange: (v: FaturamentoVinculo | null, resumo?: ResumoFaturamento) => void
}) {
  // Guarda QUAL cadastro foi recusado: o aviso so vale enquanto ele ainda for o
  // destinatario (trocar o destinatario apaga o aviso sem efeito).
  const [recusado, setRecusado] = useState<FaturamentoVinculo | null>(null)
  const mostrarRecusa = mesmoCadastro(recusado, destinatario)

  function escolher(r: DestinatarioResultado) {
    const v: FaturamentoVinculo = { tipo: r.tipo, id: r.id }
    if (mesmoCadastro(v, destinatario)) {
      setRecusado(v)
      return
    }
    setRecusado(null)
    onChange(v, { nome: r.nome, documento: r.documento, municipio: r.municipio, estado: r.estado })
  }

  return (
    <div className="space-y-3">
      <label className="flex items-center gap-2 text-sm text-slate-300 pt-1 cursor-pointer">
        <input
          type="checkbox"
          checked={ligado}
          onChange={(e) => { setRecusado(null); onLigar(e.target.checked) }}
          className="h-4 w-4 rounded border-border text-primary focus:ring-primary/50"
        />
        Faturar em outro CNPJ
      </label>
      {ligado && (
        <div className="space-y-2">
          {orfa && (
            <p className="rounded-lg border border-warning/40 bg-warning/5 px-3 py-2 text-xs text-warning">{MSG_ORFA}</p>
          )}
          {valor != null && copia ? (
            <Resumo copia={copia}>
              <Button type="button" variant="ghost" onClick={() => onChange(null)}>Trocar</Button>
            </Resumo>
          ) : (
            <>
              {orfa && copia && <Resumo copia={copia} />}
              <DestinatarioBusca
                onEscolher={escolher}
                placeholder="Buscar o cadastro de faturamento por nome, CNPJ ou CPF"
              />
              {mostrarRecusa && <p className="text-xs font-medium text-danger">{MSG_FATURAMENTO_PROPRIO}</p>}
            </>
          )}
        </div>
      )}
    </div>
  )
}
