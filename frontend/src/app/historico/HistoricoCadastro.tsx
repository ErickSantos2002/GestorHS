import { useEffect, useMemo, useState } from 'react'
import { Spinner } from '../../components/ui/Spinner'
import { ApiError } from '../../lib/api'
import {
  CAMPOS_ENDERECO, enderecosPorRegistro, formatarQuando, formatarValor, linhaEndereco, rotuloCampo,
  type RegistroHistorico,
} from './historico'

const TITULOS: Record<RegistroHistorico['acao'], string> = {
  criado: 'Cadastro criado',
  alterado: 'Cadastro alterado',
  excluido: 'Cadastro excluído',
  unificado: 'Absorveu outro cadastro',
}

export function HistoricoCadastro({ carregar, atual }: {
  carregar: () => Promise<RegistroHistorico[]>
  atual: Record<string, unknown>
}) {
  const [registros, setRegistros] = useState<RegistroHistorico[] | null>(null)
  const [erro, setErro] = useState('')

  useEffect(() => {
    let ativo = true
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setRegistros(null)
    setErro('')
    carregar()
      .then((r) => { if (ativo) setRegistros(r) })
      .catch((e) => { if (ativo) setErro(e instanceof ApiError ? e.message : 'Falha ao carregar o histórico') })
    return () => { ativo = false }
  }, [carregar])

  const enderecos = useMemo(
    () => (registros ? enderecosPorRegistro(atual, registros) : new Map()),
    [atual, registros],
  )

  if (erro) return <div className="rounded-lg bg-danger/10 border border-danger/20 px-3 py-2.5 text-sm text-danger">{erro}</div>
  if (!registros) return <div className="flex justify-center py-8"><Spinner className="w-6 h-6" /></div>
  if (registros.length === 0) {
    return <p className="text-sm text-slate-500">Nenhuma alteração registrada desde a ativação do histórico.</p>
  }

  return (
    <ol className="space-y-3">
      {registros.map((r) => {
        const end = enderecos.get(r.id)
        const outros = Object.entries(r.alteracoes).filter(([c]) => !CAMPOS_ENDERECO.includes(c))
        return (
          <li key={r.id} className="rounded-xl border border-border bg-background-surface p-4 space-y-2">
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-sm font-semibold text-slate-200">{TITULOS[r.acao]}</span>
              <span className="text-xs text-slate-500">{formatarQuando(r.quando)}</span>
            </div>
            <div className="text-xs text-slate-500">{r.usuario_nome ?? 'Sistema'} · {r.origem}</div>
            {r.absorvido_de != null && r.acao !== 'unificado' && (
              <span className="inline-block rounded border border-border px-1.5 py-0.5 text-[10px] text-slate-400">
                {`do cadastro absorvido #${r.absorvido_de}`}
              </span>
            )}
            {end && (
              <div className="rounded-lg bg-primary/10 border border-primary/20 px-3 py-2 space-y-1">
                <div className="text-[10px] font-bold tracking-wider text-primary">ENDEREÇO</div>
                {r.acao === 'unificado' ? (
                  <div className="text-sm text-slate-300">{end.antes}</div>
                ) : (
                  <div className="text-sm space-y-0.5">
                    <div className="text-slate-500 line-through">{end.antes ?? '—'}</div>
                    <div className="text-slate-100">{end.depois ?? linhaEndereco({})}</div>
                  </div>
                )}
              </div>
            )}
            {outros.length > 0 && (
              <ul className="space-y-0.5">
                {outros.map(([c, [de, para]]) => (
                  <li key={c} className="text-xs text-slate-400">
                    {`${rotuloCampo(c)}: ${formatarValor(de)} → ${formatarValor(para)}`}
                  </li>
                ))}
              </ul>
            )}
          </li>
        )
      })}
    </ol>
  )
}
