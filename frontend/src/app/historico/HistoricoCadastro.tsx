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

  if (erro) return <div className="rounded-lg bg-tint-danger border border-danger/20 px-3 py-2.5 text-sm text-on-tint-danger">{erro}</div>
  if (!registros) return <div className="flex justify-center py-8"><Spinner className="w-6 h-6" /></div>
  if (registros.length === 0) {
    return <p className="text-sm text-conteudo-muted">Nenhuma alteração registrada desde a ativação do histórico.</p>
  }

  return (
    <ol className="space-y-3">
      {registros.map((r) => {
        const end = enderecos.get(r.id)
        const outros = Object.entries(r.alteracoes).filter(([c]) => !CAMPOS_ENDERECO.includes(c))
        return (
          <li key={r.id} className="rounded-xl border border-borda bg-surface p-4 space-y-2">
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-sm font-semibold text-conteudo">{TITULOS[r.acao]}</span>
              <span className="text-xs text-conteudo-muted">{formatarQuando(r.quando)}</span>
            </div>
            <div className="text-xs text-conteudo-muted">{r.usuario_nome ?? 'Sistema'} · {r.origem}</div>
            {r.absorvido_de != null && r.acao !== 'unificado' && (
              <span className="inline-block rounded border border-borda px-1.5 py-0.5 text-xs text-conteudo-muted">
                {`do cadastro absorvido #${r.absorvido_de}`}
              </span>
            )}
            {end && (
              <div className="rounded-lg bg-action-tint border border-action-tint-border px-3 py-2 space-y-1">
                <div className="text-xs font-bold tracking-wider text-action">ENDEREÇO</div>
                {r.acao === 'unificado' ? (
                  <div className="text-sm text-conteudo">{end.antes}</div>
                ) : (
                  <div className="text-sm space-y-0.5">
                    <div className="text-conteudo-muted line-through">{end.antes ?? '—'}</div>
                    <div className="text-conteudo-heading">{end.depois ?? linhaEndereco({})}</div>
                  </div>
                )}
              </div>
            )}
            {outros.length > 0 && (
              <ul className="space-y-0.5">
                {outros.map(([c, [de, para]]) => (
                  <li key={c} className="text-xs text-conteudo-muted">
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
