import { createContext, useContext, useEffect, useMemo, useRef, useState, type FormEvent, type MouseEvent, type ReactNode } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Modal } from '../components/ui/Modal'
import { IconDownload, IconEye } from '../components/ui/icons'
import { Spinner } from '../components/ui/Spinner'
import {
  consultaApi, soDigitos, mascararCnpj,
  type Aparelho, type CertGeral, type CertItem, type ConsultaCnpj, type StatusCalibracao,
} from './api'
import {
  comBaixar, filtrarFrota, nomeAparelho, ordenarPorStatus, paginar, paginasVisiveis, separarCertificados, POR_PAGINA, TAMANHOS_PAGINA,
} from './frota'
import logo from '../assets/logo-recortado.png'

type Modo = 'cnpj' | 'serie'

const STATUS: Record<StatusCalibracao, {
  rotulo: string; plural: string; tom: 'success' | 'warning' | 'danger' | 'neutral'; cor: string; anel: string
}> = {
  vencido: { rotulo: 'Vencido', plural: 'Vencidos', tom: 'danger', cor: 'text-on-tint-danger', anel: 'border-danger ring-1 ring-danger' },
  vencendo: { rotulo: 'Vencendo', plural: 'Vencendo', tom: 'warning', cor: 'text-on-tint-warning', anel: 'border-warning ring-1 ring-warning' },
  em_dia: { rotulo: 'Em dia', plural: 'Em dia', tom: 'success', cor: 'text-on-tint-success', anel: 'border-success ring-1 ring-success' },
  sem_data: { rotulo: 'Sem data', plural: 'Sem data', tom: 'neutral', cor: 'text-conteudo', anel: 'border-borda-strong ring-1 ring-borda-strong' },
}

const TIPOS: Record<string, string> = { calibracao: 'Calibração', manutencao: 'Manutenção', venda: 'Venda' }

function dataBr(iso: string | null): string {
  if (!iso) return '—'
  const [a, m, d] = iso.slice(0, 10).split('-')
  return `${d}/${m}/${a}`
}

type PdfAberto = { url: string; titulo: string }
const VerPdf = createContext<(p: PdfAberto) => void>(() => {})

/** Celular nao mostra PDF dentro da pagina (Android baixa, iPhone so a 1a pagina): la o
 *  olho segue o link para uma aba nova. Sem matchMedia (testes), trata como computador. */
function telaGrande(): boolean {
  return typeof window.matchMedia !== 'function' || window.matchMedia('(min-width: 768px)').matches
}

const BOTAO_ICONE = 'inline-flex h-9 w-9 items-center justify-center rounded-lg transition-colors'

function AcoesPdf({ url, titulo }: { url: string; titulo: string }) {
  const ver = useContext(VerPdf)
  function abrir(e: MouseEvent) {
    if (!telaGrande()) return
    e.preventDefault()
    ver({ url, titulo })
  }
  return (
    <div className="flex shrink-0 gap-2">
      <a href={url} target="_blank" rel="noopener noreferrer" onClick={abrir}
        aria-label="Visualizar" title="Visualizar"
        className={`${BOTAO_ICONE} border border-borda-strong bg-surface text-conteudo hover:bg-surface-elevated`}>
        <IconEye className="h-4 w-4" />
      </a>
      <a href={comBaixar(url)} download aria-label="Baixar" title="Baixar"
        className={`${BOTAO_ICONE} bg-action text-on-primary hover:bg-action-hover`}>
        <IconDownload className="h-4 w-4" />
      </a>
    </div>
  )
}

function Certificado({ c, aparelho }: { c: CertItem; aparelho: string }) {
  const tipo = TIPOS[c.tipo] ?? c.tipo
  return (
    <li className="flex min-h-[2.75rem] items-center justify-between gap-3 py-1.5">
      <div className="min-w-0 text-sm">
        <p className="font-medium text-conteudo-heading">{tipo}</p>
        <p className="truncate text-xs text-conteudo-muted">
          {dataBr(c.data)}{c.numero ? ` · Nº ${c.numero}` : ''}
        </p>
      </div>
      {c.url ? (
        <AcoesPdf url={c.url} titulo={`${tipo} — ${aparelho} — ${dataBr(c.data)}`} />
      ) : (
        <p className="max-w-[11rem] shrink-0 text-right text-xs text-conteudo-muted">
          Para receber este certificado, fale com o Suporte.
        </p>
      )}
    </li>
  )
}

function CartaoAparelho({ a }: { a: Aparelho }) {
  const st = STATUS[a.status] ?? STATUS.sem_data
  const { recentes, anteriores } = separarCertificados(a.certificados)
  const [verAnteriores, setVerAnteriores] = useState(false)
  const nome = nomeAparelho(a.descricao)
  const rotulo = `${nome}${a.serie ? ` (série ${a.serie})` : ''}`
  return (
    <article className="flex h-full flex-col rounded-xl border border-borda bg-surface-elevated p-4">
      <div className="flex items-start justify-between gap-3">
        <h3 title={nome} className="line-clamp-2 min-h-[2.75rem] font-semibold leading-snug text-conteudo-heading">{nome}</h3>
        <span className="shrink-0 whitespace-nowrap"><Badge tone={st.tom}>{st.rotulo}</Badge></span>
      </div>
      <p className="mt-1 truncate text-xs text-conteudo-muted">
        Série {a.serie ?? '—'}{a.patrimonio ? ` · Patrimônio ${a.patrimonio}` : ''}
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
        <div><dt className="text-xs text-conteudo-muted">Última calibração</dt><dd className="text-conteudo-heading">{dataBr(a.ult_calibragem)}</dd></div>
        <div><dt className="text-xs text-conteudo-muted">Próxima calibração</dt><dd className="text-conteudo-heading">{dataBr(a.prox_calibragem)}</dd></div>
      </dl>
      <div className="mt-auto pt-3">
        <div className="border-t border-borda pt-1.5">
          {recentes.length > 0 ? (
            <ul className="divide-y divide-borda">{recentes.map((c, i) => <Certificado key={i} c={c} aparelho={rotulo} />)}</ul>
          ) : (
            <p className="flex min-h-[2.75rem] items-center text-xs text-conteudo-muted">Nenhum certificado disponível.</p>
          )}
          {verAnteriores && (
            <ul className="divide-y divide-borda border-t border-borda">
              {anteriores.map((c, i) => <Certificado key={i} c={c} aparelho={rotulo} />)}
            </ul>
          )}
        </div>
        <div className="h-5">
          {anteriores.length > 0 && !verAnteriores && (
            <button type="button" onClick={() => setVerAnteriores(true)}
              className="text-xs font-semibold text-conteudo-link hover:underline">
              Ver anteriores ({anteriores.length})
            </button>
          )}
        </div>
      </div>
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
  const [tamanho, setTamanho] = useState<number>(POR_PAGINA)
  const [pdfAberto, setPdfAberto] = useState<PdfAberto | null>(null)
  const topoLista = useRef<HTMLDivElement>(null)

  const visiveis = useMemo(
    () => filtrarFrota(ordenarPorStatus(aparelhos ?? []), { status: filtroStatus, termo: filtroTermo }),
    [aparelhos, filtroStatus, filtroTermo],
  )
  const pag = paginar(visiveis, pagina, tamanho)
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
    setFiltroStatus(null); setFiltroTermo(''); setPagina(1); setTamanho(POR_PAGINA)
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

  const inicio = (pag.pagina - 1) * tamanho + 1

  return (
    <VerPdf.Provider value={setPdfAberto}>
    <div className="min-h-screen bg-surface-base text-conteudo-heading">
      <header className="border-b border-borda bg-[radial-gradient(120%_140%_at_50%_0%,rgba(16,185,129,0.22),transparent_60%)] px-4 pt-8 pb-6">
        <div className="mx-auto w-full max-w-md text-center">
          <img src={logo} alt="Health & Safety" className="mx-auto h-12 w-auto" />
          <h1 className="mt-4 text-2xl font-extrabold">Certificados dos seus aparelhos</h1>
          <p className="text-sm text-conteudo-muted">Calibração e manutenção — Health &amp; Safety</p>

          <div className="mt-5 grid grid-cols-2 gap-2" role="tablist">
            {(['cnpj', 'serie'] as const).map((m) => (
              <button
                key={m} type="button" role="tab" aria-selected={modo === m} onClick={() => trocarModo(m)}
                className={`rounded-lg px-3 py-2.5 text-sm font-semibold border transition-colors ${
                  modo === m ? 'bg-action text-on-primary border-action' : 'border-borda text-conteudo hover:bg-surface-elevated'}`}
              >
                {m === 'cnpj' ? 'CNPJ' : 'Série'}
              </button>
            ))}
          </div>

          <form onSubmit={enviar} className="mt-3 space-y-3 text-left">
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
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl space-y-5 px-4 py-6">
        {carregando && <div className="flex justify-center py-6"><Spinner className="w-6 h-6" /></div>}
        {erro && <p role="alert" className="mx-auto max-w-md rounded-lg border border-danger/40 bg-tint-danger p-3 text-sm text-on-tint-danger">{erro}</p>}

        {cnpjRes && (
          <section className="space-y-3">
            <div>
              {cnpjRes.nome && <h2 className="text-lg font-bold">{cnpjRes.nome}</h2>}
              <p className="text-xs text-conteudo-muted">
                CNPJ {mascararCnpj(cnpjRes.cnpj)} · {cnpjRes.aparelhos.length} {cnpjRes.aparelhos.length === 1 ? 'aparelho' : 'aparelhos'}
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {(Object.keys(STATUS) as StatusCalibracao[]).map((k) => {
                const ligado = filtroStatus === k
                const qtd = cnpjRes.resumo[k] ?? 0
                return (
                  <button
                    key={k} type="button" aria-pressed={ligado} aria-label={`${STATUS[k].rotulo}: ${qtd}`}
                    disabled={qtd === 0 && !ligado}
                    title={ligado ? 'Mostrar todos' : `Mostrar só ${STATUS[k].plural.toLowerCase()}`}
                    onClick={() => { setFiltroStatus(ligado ? null : k); setPagina(1) }}
                    className={`rounded-xl border bg-surface-elevated p-4 text-left transition hover:border-borda-strong disabled:cursor-default disabled:opacity-40 disabled:hover:border-borda ${
                      ligado ? STATUS[k].anel : 'border-borda'}`}
                  >
                    <span className={`block text-2xl font-extrabold ${STATUS[k].cor}`}>{qtd}</span>
                    <span className="text-sm text-conteudo-muted">{STATUS[k].plural}</span>
                  </button>
                )
              })}
            </div>
          </section>
        )}

        <div ref={topoLista} className="scroll-mt-4" />
        {ehFrota && (filtroStatus || aparelhos!.length > POR_PAGINA) && (
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <p className="text-sm text-conteudo-muted">
              {filtroStatus ? (
                <>Mostrando só <b className={STATUS[filtroStatus].cor}>{STATUS[filtroStatus].plural.toLowerCase()}</b> ·{' '}
                  <button type="button" className="underline hover:text-conteudo" onClick={() => { setFiltroStatus(null); setPagina(1) }}>
                    ver todos
                  </button></>
              ) : 'Vencidos aparecem primeiro.'}
            </p>
            {aparelhos!.length > POR_PAGINA && (
              <div className="sm:w-72">
                <Input
                  id="consulta-filtro"
                  label="Filtrar por série ou patrimônio"
                  placeholder="Digite parte da série ou do patrimônio"
                  value={filtroTermo}
                  onChange={(e) => { setFiltroTermo(e.target.value); setPagina(1) }}
                />
              </div>
            )}
          </div>
        )}

        {aparelhos && aparelhos.length === 0 && !erro && (
          <p className="text-sm text-conteudo-muted">Nenhum aparelho encontrado.</p>
        )}
        {aparelhos && aparelhos.length > 0 && visiveis.length === 0 && (
          <p className="text-sm text-conteudo-muted">Nenhum aparelho com esse filtro.</p>
        )}
        {pag.itens.length > 0 && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {pag.itens.map((a) => <CartaoAparelho key={a.id} a={a} />)}
          </div>
        )}

        {(pag.paginas > 1 || (ehFrota && visiveis.length > POR_PAGINA)) && (
          <nav aria-label="Paginação" className="flex flex-col items-center gap-3 sm:flex-row sm:justify-between">
            <div className="flex items-center gap-2 text-sm text-conteudo-muted">
              <span>{inicio}–{inicio + pag.itens.length - 1} de {pag.total}</span>
              <span aria-hidden>·</span>
              <select
                aria-label="Aparelhos por página" value={tamanho}
                onChange={(e) => { setTamanho(Number(e.target.value)); setPagina(1) }}
                className="rounded-md border border-borda-strong bg-surface px-2 py-1 text-conteudo"
              >
                {TAMANHOS_PAGINA.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
              <span>por página</span>
            </div>
            {pag.paginas > 1 && (
              <div className="flex items-center gap-1">
                <BotaoPagina rotulo="Página anterior" disabled={pag.pagina === 1} onClick={() => mudarPagina(pag.pagina - 1)}>‹</BotaoPagina>
                {paginasVisiveis(pag.pagina, pag.paginas).map((p, i) => p === '…'
                  ? <span key={`r${i}`} className="px-1 text-conteudo-muted">…</span>
                  : (
                    <BotaoPagina key={p} rotulo={`Página ${p}`} atual={p === pag.pagina} onClick={() => mudarPagina(p)}>{p}</BotaoPagina>
                  ))}
                <BotaoPagina rotulo="Próxima página" disabled={pag.pagina === pag.paginas} onClick={() => mudarPagina(pag.pagina + 1)}>›</BotaoPagina>
              </div>
            )}
          </nav>
        )}

        {gerais.length > 0 && (
          <footer className="space-y-2 border-t border-borda pt-6">
            <h2 className="font-semibold">Certificados da Health &amp; Safety</h2>
            <ul className="grid gap-x-6 sm:grid-cols-2">
              {gerais.map((g) => (
                <li key={g.id} className="flex items-center justify-between gap-3 border-t border-borda py-2">
                  <div className="min-w-0 text-sm">
                    <p className="text-conteudo-heading">{g.nome}</p>
                    <p className="text-xs text-conteudo-muted">{dataBr(g.data)}</p>
                  </div>
                  {g.url && <AcoesPdf url={g.url} titulo={g.nome} />}
                </li>
              ))}
            </ul>
          </footer>
        )}
      </main>

      <Modal open={pdfAberto != null} onClose={() => setPdfAberto(null)} size="5xl" title={pdfAberto?.titulo ?? ''}
        footer={pdfAberto && (
          <a href={comBaixar(pdfAberto.url)} download aria-label="Baixar"
            className="ml-auto inline-flex items-center gap-2 rounded-lg bg-action px-4 py-2 text-sm font-semibold text-on-primary hover:bg-action-hover">
            <IconDownload className="h-4 w-4" /> Baixar
          </a>
        )}>
        {pdfAberto && (
          <iframe src={pdfAberto.url} title={`Certificado — ${pdfAberto.titulo}`}
            className="h-[70vh] w-full rounded-lg border border-borda bg-white" />
        )}
      </Modal>
    </div>
    </VerPdf.Provider>
  )
}

function BotaoPagina({ rotulo, atual = false, disabled = false, onClick, children }: {
  rotulo: string; atual?: boolean; disabled?: boolean; onClick: () => void; children: ReactNode
}) {
  return (
    <button
      type="button" aria-label={rotulo} aria-current={atual ? 'page' : undefined} disabled={disabled} onClick={onClick}
      className={`min-w-9 rounded-lg border px-2.5 py-1.5 text-sm font-semibold transition-colors disabled:opacity-40 ${
        atual ? 'border-action bg-action text-on-primary' : 'border-borda text-conteudo hover:bg-surface-elevated'}`}
    >
      {children}
    </button>
  )
}
