import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Spinner } from '../components/ui/Spinner'
import {
  consultaApi, soDigitos, mascararCnpj,
  type Aparelho, type CertGeral, type CertItem, type ConsultaCnpj, type StatusCalibracao,
} from './api'
import { filtrarFrota, ordenarPorStatus, paginar, separarCertificados, POR_PAGINA } from './frota'

type Modo = 'cnpj' | 'serie'

const STATUS: Record<StatusCalibracao, { rotulo: string; tom: 'primary' | 'warning' | 'danger' | 'neutral' }> = {
  em_dia: { rotulo: 'Em dia', tom: 'primary' },
  vencendo: { rotulo: 'Vencendo', tom: 'warning' },
  vencido: { rotulo: 'Vencido', tom: 'danger' },
  sem_data: { rotulo: 'Sem data', tom: 'neutral' },
}

const TIPOS: Record<string, string> = { calibracao: 'Calibração', manutencao: 'Manutenção', venda: 'Venda' }

function dataBr(iso: string | null): string {
  if (!iso) return '—'
  const [a, m, d] = iso.slice(0, 10).split('-')
  return `${d}/${m}/${a}`
}

function Certificado({ c }: { c: CertItem }) {
  return (
    <li className="flex items-center justify-between gap-3 py-2 border-t border-border first:border-t-0">
      <div className="text-sm min-w-0">
        <p className="font-medium text-slate-100">{TIPOS[c.tipo] ?? c.tipo}</p>
        <p className="text-xs text-slate-500 truncate">
          {dataBr(c.data)}{c.numero ? ` · Nº ${c.numero}` : ''}
        </p>
      </div>
      {!c.url && (
        <p className="shrink-0 max-w-[12rem] text-right text-xs text-slate-500">
          Para receber este certificado, fale com o Suporte.
        </p>
      )}
      {c.url && (
        <a
          href={c.url} target="_blank" rel="noopener noreferrer"
          className="shrink-0 px-3 py-2 text-sm font-semibold rounded-lg bg-primary text-white hover:bg-primary-600"
        >
          Baixar PDF
        </a>
      )}
    </li>
  )
}

function CartaoAparelho({ a }: { a: Aparelho }) {
  const st = STATUS[a.status] ?? STATUS.sem_data
  const { recentes, anteriores } = separarCertificados(a.certificados)
  const [verAnteriores, setVerAnteriores] = useState(false)
  return (
    <article className="rounded-xl border border-border bg-background-elevated p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-semibold text-slate-100">{a.descricao ?? 'Aparelho'}</h3>
          <p className="text-xs text-slate-500">
            Série {a.serie ?? '—'}{a.patrimonio ? ` · Patrimônio ${a.patrimonio}` : ''}
          </p>
        </div>
        <Badge tone={st.tom}>{st.rotulo}</Badge>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
        <div><dt className="text-xs text-slate-500">Última calibração</dt><dd className="text-slate-100">{dataBr(a.ult_calibragem)}</dd></div>
        <div><dt className="text-xs text-slate-500">Próxima calibração</dt><dd className="text-slate-100">{dataBr(a.prox_calibragem)}</dd></div>
      </dl>
      {recentes.length > 0 && (
        <ul className="mt-3">{recentes.map((c, i) => <Certificado key={i} c={c} />)}</ul>
      )}
      {anteriores.length > 0 && (
        verAnteriores ? (
          <ul className="border-t border-border">{anteriores.map((c, i) => <Certificado key={i} c={c} />)}</ul>
        ) : (
          <button type="button" onClick={() => setVerAnteriores(true)}
            className="mt-1 text-xs font-semibold text-primary hover:underline">
            Ver anteriores ({anteriores.length})
          </button>
        )
      )}
    </article>
  )
}

export function ConsultaPage() {
  const params = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const modoUrl: Modo | null = params.cnpj ? 'cnpj' : params.serie ? 'serie' : null
  const valorUrl = params.cnpj ?? params.serie ?? ''

  const [modo, setModo] = useState<Modo>(modoUrl ?? 'cnpj')
  const [texto, setTexto] = useState(modoUrl === 'cnpj' ? mascararCnpj(valorUrl) : valorUrl)
  const [carregando, setCarregando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)
  const [cnpjRes, setCnpjRes] = useState<ConsultaCnpj | null>(null)
  const [aparelhos, setAparelhos] = useState<Aparelho[] | null>(null)
  const [gerais, setGerais] = useState<CertGeral[]>([])
  const [filtroStatus, setFiltroStatus] = useState<StatusCalibracao | null>(null)
  const [filtroTermo, setFiltroTermo] = useState('')
  const [pagina, setPagina] = useState(1)
  const topoLista = useRef<HTMLDivElement>(null)

  const visiveis = useMemo(
    () => filtrarFrota(ordenarPorStatus(aparelhos ?? []), { status: filtroStatus, termo: filtroTermo }),
    [aparelhos, filtroStatus, filtroTermo],
  )
  const pag = paginar(visiveis, pagina)
  const ehFrota = cnpjRes != null && (aparelhos?.length ?? 0) > 0

  function mudarPagina(p: number) {
    setPagina(p)
    topoLista.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
  }

  useEffect(() => {
    let ativo = true
    consultaApi.gerais().then((g) => { if (ativo) setGerais(g) }).catch(() => { if (ativo) setGerais([]) })
    return () => { ativo = false }
  }, [])

  // A URL e a fonte da verdade: abrir o link direto ou enviar o formulario fazem a mesma busca.
  useEffect(() => {
    if (!modoUrl) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setCarregando(false); setErro(null); setCnpjRes(null); setAparelhos(null)
      return
    }
    let cancelado = false
    setModo(modoUrl)
    setTexto(modoUrl === 'cnpj' ? mascararCnpj(valorUrl) : valorUrl)
    setCarregando(true); setErro(null); setCnpjRes(null); setAparelhos(null)
    setFiltroStatus(null); setFiltroTermo(''); setPagina(1)
    const busca = modoUrl === 'cnpj'
      ? consultaApi.cnpj(valorUrl).then((r) => { if (!cancelado) { setCnpjRes(r); setAparelhos(r.aparelhos) } })
      : consultaApi.serie(valorUrl).then((r) => { if (!cancelado) setAparelhos(r.aparelhos) })
    busca
      .catch((e: Error) => { if (!cancelado) setErro(e.message) })
      .finally(() => { if (!cancelado) setCarregando(false) })
    return () => { cancelado = true }
  }, [modoUrl, valorUrl, location.key])

  function enviar(e: FormEvent) {
    e.preventDefault()
    const v = modo === 'cnpj' ? soDigitos(texto) : texto.trim()
    if (!v) {
      setErro(modo === 'cnpj' ? 'Informe o CNPJ.' : 'Informe o número de série.')
      return
    }
    navigate(`/consulta/${modo}/${encodeURIComponent(v)}`)
  }

  function trocarModo(m: Modo) {
    setModo(m); setTexto('')
  }

  return (
    <div className="min-h-screen bg-background text-slate-100">
      <header className="border-b border-border px-4 py-4 text-center">
        <h1 className="text-lg font-bold">Health &amp; Safety</h1>
        <p className="text-sm text-slate-500">Consulta de certificados</p>
      </header>

      <main className="mx-auto w-full max-w-2xl space-y-4 px-4 py-6">
        <div className="grid grid-cols-2 gap-2" role="tablist">
          {(['cnpj', 'serie'] as const).map((m) => (
            <button
              key={m} type="button" role="tab" aria-selected={modo === m} onClick={() => trocarModo(m)}
              className={`rounded-lg px-3 py-2.5 text-sm font-semibold border ${
                modo === m ? 'bg-primary text-white border-primary' : 'border-border text-slate-300'}`}
            >
              {m === 'cnpj' ? 'CNPJ' : 'Série'}
            </button>
          ))}
        </div>

        <form onSubmit={enviar} className="space-y-3">
          <Input
            id="consulta-valor"
            label={modo === 'cnpj' ? 'CNPJ' : 'Número de série'}
            inputMode={modo === 'cnpj' ? 'numeric' : 'text'}
            placeholder={modo === 'cnpj' ? '00.000.000/0000-00' : 'Ex.: 12345'}
            value={texto}
            onChange={(e) => setTexto(modo === 'cnpj' ? mascararCnpj(e.target.value) : e.target.value)}
          />
          <Button type="submit" className="w-full" disabled={carregando}>Consultar</Button>
        </form>

        {carregando && <div className="flex justify-center py-6"><Spinner className="w-6 h-6" /></div>}
        {erro && <p role="alert" className="rounded-lg border border-danger/40 bg-danger/10 p-3 text-sm text-danger">{erro}</p>}

        {cnpjRes && (
          <section className="space-y-1">
            {cnpjRes.nome && <h2 className="font-semibold">{cnpjRes.nome}</h2>}
            <p className="text-xs text-slate-500">CNPJ {mascararCnpj(cnpjRes.cnpj)}</p>
            <div className="flex flex-wrap gap-2 pt-1">
              {(Object.keys(STATUS) as StatusCalibracao[]).map((k) => {
                const ligado = filtroStatus === k
                const qtd = cnpjRes.resumo[k] ?? 0
                return (
                  <button key={k} type="button" aria-pressed={ligado} disabled={qtd === 0 && !ligado}
                    title={ligado ? 'Mostrar todos' : `Mostrar só ${STATUS[k].rotulo.toLowerCase()}`}
                    onClick={() => { setFiltroStatus(ligado ? null : k); setPagina(1) }}
                    className={`rounded-full transition disabled:opacity-40 disabled:cursor-default ${
                      ligado ? 'ring-2 ring-primary ring-offset-2 ring-offset-background' : filtroStatus ? 'opacity-50' : ''}`}>
                    <Badge tone={STATUS[k].tom}>{STATUS[k].rotulo}: {qtd}</Badge>
                  </button>
                )
              })}
            </div>
          </section>
        )}

        {aparelhos && aparelhos.length === 0 && !erro && (
          <p className="text-sm text-slate-500">Nenhum aparelho encontrado.</p>
        )}
        <div ref={topoLista} className="scroll-mt-4" />
        {ehFrota && aparelhos!.length > POR_PAGINA && (
          <Input
            id="consulta-filtro"
            label="Filtrar por série ou patrimônio"
            placeholder="Digite parte da série ou do patrimônio"
            value={filtroTermo}
            onChange={(e) => { setFiltroTermo(e.target.value); setPagina(1) }}
          />
        )}
        {aparelhos && aparelhos.length > 0 && visiveis.length === 0 && (
          <p className="text-sm text-slate-500">Nenhum aparelho com esse filtro.</p>
        )}
        {pag.itens.map((a) => <CartaoAparelho key={a.id} a={a} />)}
        {pag.paginas > 1 && (
          <nav aria-label="Paginação" className="flex items-center justify-between gap-3 pt-1">
            <Button variant="secondary" type="button" disabled={pag.pagina === 1} onClick={() => mudarPagina(pag.pagina - 1)}>
              Anterior
            </Button>
            <span className="text-sm text-slate-400">
              {(pag.pagina - 1) * POR_PAGINA + 1}–{(pag.pagina - 1) * POR_PAGINA + pag.itens.length} de {pag.total}
            </span>
            <Button variant="secondary" type="button" disabled={pag.pagina === pag.paginas} onClick={() => mudarPagina(pag.pagina + 1)}>
              Próxima
            </Button>
          </nav>
        )}

        {gerais.length > 0 && (
          <footer className="space-y-2 border-t border-border pt-6">
            <h2 className="font-semibold">Certificados da Health &amp; Safety</h2>
            <ul>
              {gerais.map((g) => (
                <li key={g.id} className="flex items-center justify-between gap-3 py-2 border-t border-border first:border-t-0">
                  <div className="min-w-0 text-sm">
                    <p className="text-slate-100">{g.nome}</p>
                    <p className="text-xs text-slate-500">{dataBr(g.data)}</p>
                  </div>
                  {g.url && (
                    <a href={g.url} target="_blank" rel="noopener noreferrer"
                      className="shrink-0 px-3 py-2 text-sm font-semibold rounded-lg border border-border text-slate-300 hover:bg-background-elevated">
                      Baixar PDF
                    </a>
                  )}
                </li>
              ))}
            </ul>
          </footer>
        )}
      </main>
    </div>
  )
}
