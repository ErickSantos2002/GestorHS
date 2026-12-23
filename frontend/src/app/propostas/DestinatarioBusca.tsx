import { useEffect, useState } from 'react'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { IconSearch } from '../../components/ui/icons'
import { formatarDocumento, soDigitos } from '../../lib/documento'
import { destinatariosApi, type DestinatarioResultado } from '../empresas/api'

const inputClass = 'w-full pl-9 px-3 py-2 text-sm rounded-lg border border-borda-strong bg-surface text-conteudo-heading placeholder:text-conteudo-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-action focus:border-transparent transition-colors'

/** Termo que é um documento completo digitado (só dígitos e pontuação). */
function documentoCompleto(termo: string): string | null {
  if (!/^[\d.\-/\s]+$/.test(termo)) return null
  const d = soDigitos(termo)
  return d.length === 11 || d.length === 14 ? d : null
}

export function DestinatarioBusca({ onEscolher, onCadastrarEmpresa, placeholder }: {
  onEscolher: (r: DestinatarioResultado) => void
  /** Sem ele, a busca nao oferece "Cadastrar empresa" (ex.: faturamento em outro CNPJ). */
  onCadastrarEmpresa?: (documento: string) => void
  placeholder?: string
}) {
  const [termo, setTermo] = useState('')
  const [resultados, setResultados] = useState<DestinatarioResultado[] | null>(null)
  const [buscando, setBuscando] = useState(false)
  const [erro, setErro] = useState(false)

  useEffect(() => {
    const q = termo.trim()
    if (q.length < 2) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setResultados(null)
      setErro(false)
      return
    }
    let vivo = true
    setBuscando(true)
    setErro(false)
    destinatariosApi.buscar(q)
      .then((r) => { if (vivo) setResultados(r) })
      .catch(() => { if (vivo) { setErro(true); setResultados(null) } })
      .finally(() => { if (vivo) setBuscando(false) })
    return () => { vivo = false }
  }, [termo])

  const documento = documentoCompleto(termo)

  return (
    <div className="relative">
      <span className="absolute left-3 top-2.5 text-conteudo-muted pointer-events-none"><IconSearch className="w-4 h-4" /></span>
      <input value={termo} onChange={(e) => setTermo(e.target.value)} className={inputClass}
        placeholder={placeholder ?? 'Buscar cliente ou empresa por nome, CNPJ ou CPF'} />
      {buscando && <p className="mt-1 text-xs text-conteudo-muted">Buscando…</p>}
      {!buscando && erro && <p className="mt-1 text-xs text-on-tint-danger">Falha ao buscar. Tente de novo.</p>}
      {!buscando && resultados && resultados.length > 0 && (
        <ul className="mt-1.5 divide-y divide-borda rounded-lg border border-borda overflow-hidden max-h-60 overflow-y-auto">
          {resultados.map((r) => (
            <li key={`${r.tipo}-${r.id}`}>
              <button type="button" onClick={() => onEscolher(r)}
                className="w-full text-left px-3 py-2.5 text-sm hover:bg-surface-elevated transition-colors">
                <span className="flex items-center gap-2">
                  <span className="font-semibold text-conteudo">{r.nome ?? `#${r.id}`}</span>
                  <Badge tone={r.tipo === 'cliente' ? 'primary' : 'info'}>
                    {r.tipo === 'cliente' ? 'Cliente' : r.matriz_nome ? `Empresa · matriz ${r.matriz_nome}` : 'Empresa · sem matriz'}
                  </Badge>
                </span>
                <span className="block text-xs text-conteudo-muted">
                  {formatarDocumento(r.documento)}{r.municipio ? ` · ${r.municipio}/${r.estado ?? ''}` : ''}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {!buscando && !erro && resultados && resultados.length === 0 && (
        <div className="mt-1.5 flex flex-wrap items-center gap-3">
          <p className="text-xs text-conteudo-muted">Nenhum cliente ou empresa encontrado.</p>
          {documento && onCadastrarEmpresa && (
            <Button type="button" variant="secondary" onClick={() => onCadastrarEmpresa(documento)}>
              Cadastrar empresa com este documento
            </Button>
          )}
        </div>
      )}
    </div>
  )
}
