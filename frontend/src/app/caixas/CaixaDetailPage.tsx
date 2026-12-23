import { useEffect, useState, type FormEvent } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { Modal } from '../../components/ui/Modal'
import { Input } from '../../components/ui/Input'
import { Table, TH, TD } from '../../components/ui/Table'
import { Badge } from '../../components/ui/Badge'
import { useAuth } from '../../auth/AuthContext'
import { podeAbrirOS, podeAvancarCaixa, podeCancelarCaixa, podeMarcarSemConserto, podeAnexarNotaFiscal, podeAvancarSemNotaFiscal, podeSepararCaixa } from '../../auth/roles'
import { apiJson, ApiError } from '../../lib/api'
import { cn } from '../../lib/utils'
import { caixasApi, formatData, type CaixaDetalhe } from './api'
import { AbrirOSModal } from '../ordens/AbrirOSModal'
import { AvancarCaixaModal } from './AvancarCaixaModal'
import { ClientePrincipalModal } from './ClientePrincipalModal'
import { SemConsertoModal } from './SemConsertoModal'
import { NotaFiscalCaixaModal } from './NotaFiscalCaixaModal'
import { PropostaCaixaCard } from './PropostaCaixaCard'
import { TRANSICOES, faseAtiva, faseCancelada, posicaoFase } from '../ordens/api'
import { STATUS_CALIBRACAO, type StatusCalibracao } from '../frota/api'
import { PageContainer, DetailGrid, DetailMain, DetailAside } from '../../components/ui/Page'

// Shape retornado por /equipamentos-cliente?q=...&limit=
interface EquipClientePicker {
  id: number
  cliente_nome: string | null
  equipamento_descricao: string | null
  serie: string | null
  os_atual: number | null
  // Já vêm no endpoint /equipamentos-cliente (FrotaListOut); usados na etiqueta do picker.
  prox_calibragem: string | null
  status_calibracao: StatusCalibracao
}

interface EquipPickerPage {
  items: EquipClientePicker[]
  total: number
}

export function CaixaDetailPage() {
  const { id } = useParams<{ id: string }>()
  const caixaId = Number(id)
  const { user } = useAuth()
  const navigate = useNavigate()
  const podeEscrever = podeAbrirOS(user)
  const podeSemConserto = podeMarcarSemConserto(user)
  const podeAnexarNF = podeAnexarNotaFiscal(user)

  const [caixa, setCaixa] = useState<CaixaDetalhe | null>(null)
  const [carregando, setCarregando] = useState(true)
  const [erro, setErro] = useState('')

  // Obs editável
  const [obs, setObs] = useState('')
  const [salvandoObs, setSalvandoObs] = useState(false)
  const [erroObs, setErroObs] = useState('')

  // Erro de ações sobre OS (remover/etc.)
  const [erroAcao, setErroAcao] = useState('')

  // Avançar caixa
  const [avancarCaixaAberto, setAvancarCaixaAberto] = useState(false)
  const [avancandoCaixa, setAvancandoCaixa] = useState(false)

  // Cliente principal (Recebido multi-cliente)
  const [principalAberto, setPrincipalAberto] = useState(false)

  // Cancelar caixa
  const [cancelarCaixaAberto, setCancelarCaixaAberto] = useState(false)
  const [motivoCancelar, setMotivoCancelar] = useState('')
  const [erroCancelar, setErroCancelar] = useState('')
  const [cancelandoCaixa, setCancelandoCaixa] = useState(false)

  // Reabrir caixa encerrada como caixa nova
  const [reabrirAberto, setReabrirAberto] = useState(false)
  const [reabrindo, setReabrindo] = useState(false)
  const [erroReabrir, setErroReabrir] = useState('')

  // Sem conserto (por OS, fase 5)
  const [semConsertoOsId, setSemConsertoOsId] = useState<number | null>(null)

  // Anexar nota fiscal da caixa (janela Financeiro..Preparando Retorno)
  const [notaFiscalAberta, setNotaFiscalAberta] = useState(false)
  const [removendoNota, setRemovendoNota] = useState<number | null>(null)

  // Separar OS marcadas numa caixa nova (mesma fase)
  const [selecionadas, setSelecionadas] = useState<Set<number>>(new Set())
  const [separarAberto, setSepararAberto] = useState(false)
  const [separando, setSeparando] = useState(false)
  const [erroSeparar, setErroSeparar] = useState('')

  // Modal: Mover OS para outra caixa
  const [moverOsId, setMoverOsId] = useState<number | null>(null)
  const [caixaDestino, setCaixaDestino] = useState('')
  const [erroMover, setErroMover] = useState('')
  const [movendo, setMovendo] = useState(false)

  // Modal: Picker de equipamento para "Abrir OS"
  const [pickerAberto, setPickerAberto] = useState(false)
  const [pickerQ, setPickerQ] = useState('')
  const [pickerResultados, setPickerResultados] = useState<EquipClientePicker[]>([])
  const [pickerCarregando, setPickerCarregando] = useState(false)
  const [pickerErro, setPickerErro] = useState('')
  const [equipSelecionado, setEquipSelecionado] = useState<EquipClientePicker | null>(null)

  function carregar() {
    setCarregando(true)
    setErro('')
    // Recarregar (Mover, cancelar OS, outra caixa pela mesma rota) pode tirar da
    // caixa uma OS que estava marcada: a selecao recomeca.
    setSelecionadas(new Set())
    caixasApi.obter(caixaId)
      .then((c) => {
        setCaixa(c)
        setObs(c.obs ?? '')
        setCarregando(false)
      })
      .catch((e) => {
        setErro(e instanceof ApiError ? e.message : 'Falha ao carregar caixa')
        setCarregando(false)
      })
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    carregar()
  }, [caixaId]) // eslint-disable-line react-hooks/exhaustive-deps

  async function salvarObs(e: FormEvent) {
    e.preventDefault()
    if (!caixa) return
    setSalvandoObs(true)
    setErroObs('')
    try {
      await caixasApi.atualizar(caixaId, { obs: obs.trim() || null })
      carregar()
    } catch (err) {
      setErroObs(err instanceof ApiError ? err.message : 'Falha ao salvar')
    } finally {
      setSalvandoObs(false)
    }
  }

  async function avancarCaixaDireto(semNotaFiscal = false) {
    setAvancandoCaixa(true)
    setErroAcao('')
    // A repeticao acontece FORA do try: chamar de dentro faria o `finally`
    // limpar o "avancando" logo depois de a segunda tentativa comecar.
    let repetirSemNota = false
    try {
      await caixasApi.avancar(caixaId, { obs: null, cod_retorno: null, sem_nota_fiscal: semNotaFiscal || undefined })
      carregar()
    } catch (err) {
      // Caixa do modelo antigo, sem nota para anexar: em vez de deixar o
      // Administrador travado, oferece a dispensa aqui — que fica registrada no
      // historico da OS. Para as demais funcoes segue sendo so o erro.
      repetirSemNota = err instanceof ApiError && err.status === 409 && !semNotaFiscal
        && podeAvancarSemNotaFiscal(user)
        && window.confirm(
          'Esta caixa não tem nota fiscal anexada.\n\n'
          + 'Como Administrador, você pode avançá-la mesmo assim — isso fica '
          + 'registrado no histórico das OS. Avançar sem a nota?')
      if (!repetirSemNota) {
        setErroAcao(err instanceof ApiError ? err.message : 'Falha ao avançar caixa')
      }
    } finally {
      setAvancandoCaixa(false)
    }
    if (repetirSemNota) await avancarCaixaDireto(true)
  }

  function clicarAvancarCaixa() {
    if (!caixa || caixa.fase == null) return
    if (caixa.fase === 4 && clientesDistintos.length > 1) {
      setPrincipalAberto(true)
    } else if (TRANSICOES[caixa.fase]?.pedeCodRetorno) {
      setAvancarCaixaAberto(true)
    } else {
      avancarCaixaDireto()
    }
  }

  async function confirmarPrincipal(clienteId: number) {
    setAvancandoCaixa(true)
    setErroAcao('')
    try {
      await caixasApi.avancar(caixaId, { cliente_principal: clienteId, obs: null, cod_retorno: null })
      setPrincipalAberto(false)
      carregar()
    } catch (err) {
      setErroAcao(err instanceof ApiError ? err.message : 'Falha ao avançar caixa')
    } finally {
      setAvancandoCaixa(false)
    }
  }

  async function confirmarCancelarCaixa(e: FormEvent) {
    e.preventDefault()
    if (!motivoCancelar.trim()) {
      setErroCancelar('Motivo é obrigatório.')
      return
    }
    setCancelandoCaixa(true)
    setErroCancelar('')
    try {
      await caixasApi.cancelar(caixaId, { motivo: motivoCancelar.trim() })
      setCancelarCaixaAberto(false)
      setMotivoCancelar('')
      carregar()
    } catch (err) {
      setErroCancelar(err instanceof ApiError ? err.message : 'Falha ao cancelar caixa')
    } finally {
      setCancelandoCaixa(false)
    }
  }

  async function confirmarReabrir() {
    setReabrindo(true)
    setErroReabrir('')
    try {
      const nova = await caixasApi.reabrir(caixaId)
      setReabrirAberto(false)
      navigate(`/app/caixas/${nova.id}`)
    } catch (err) {
      setErroReabrir(err instanceof ApiError ? err.message : 'Falha ao reabrir a caixa')
    } finally {
      setReabrindo(false)
    }
  }

  function alternarSelecao(osId: number) {
    setSelecionadas((atual) => {
      const nova = new Set(atual)
      if (nova.has(osId)) nova.delete(osId)
      else nova.add(osId)
      return nova
    })
  }

  async function confirmarSeparar() {
    setSeparando(true)
    setErroSeparar('')
    try {
      const nova = await caixasApi.separar(caixaId, marcadas.map((o) => o.id))
      setSepararAberto(false)
      setSelecionadas(new Set())
      navigate(`/app/caixas/${nova.id}`)
    } catch (err) {
      setErroSeparar(err instanceof ApiError ? err.message : 'Falha ao separar a caixa')
    } finally {
      setSeparando(false)
    }
  }

  async function confirmarMover(e: FormEvent) {
    e.preventDefault()
    const destino = Number(caixaDestino)
    if (!destino || !moverOsId) return
    setMovendo(true)
    setErroMover('')
    try {
      await caixasApi.vincularOrdem(destino, moverOsId)
      setMoverOsId(null)
      setCaixaDestino('')
      carregar()
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setErroMover('Caixa destino não encontrada.')
      } else {
        // 409 = caixa destino finalizada não aceita vínculos (mensagem vem do backend)
        setErroMover(err instanceof ApiError ? err.message : 'Falha ao mover OS')
      }
    } finally {
      setMovendo(false)
    }
  }

  async function onRemoverNota(notaId: number) {
    setErroAcao('')
    try {
      await caixasApi.removerNotaFiscalCaixa(caixaId, notaId)
      setRemovendoNota(null)
      carregar()
    } catch (err) {
      setErroAcao(err instanceof ApiError ? err.message : 'Falha ao remover a nota fiscal')
    }
  }

  async function buscarEquipamentos(q: string) {
    setPickerCarregando(true)
    setPickerErro('')
    try {
      const sp = new URLSearchParams({ q, limit: '10' })
      const res = await apiJson<EquipPickerPage>(`/equipamentos-cliente?${sp.toString()}`)
      setPickerResultados(res.items)
    } catch (err) {
      setPickerErro(err instanceof ApiError ? err.message : 'Falha ao buscar equipamentos')
    } finally {
      setPickerCarregando(false)
    }
  }

  function onPickerBuscar(e: FormEvent) {
    e.preventDefault()
    buscarEquipamentos(pickerQ.trim())
  }

  function abrirPicker() {
    setPickerQ('')
    setPickerResultados([])
    setPickerErro('')
    setEquipSelecionado(null)
    setPickerAberto(true)
  }

  if (carregando) {
    return (
      <div className="flex justify-center py-20">
        <Spinner className="w-8 h-8" />
      </div>
    )
  }

  if (erro || !caixa) {
    return (
      <div className="px-4 md:px-6 py-6">
        <Link to="/app/caixas" className="text-sm text-conteudo-muted hover:text-conteudo flex items-center gap-1 mb-4">
          ← Caixas
        </Link>
        <div className="rounded-lg bg-tint-danger border border-danger/20 px-4 py-3 text-sm text-on-tint-danger">
          {erro || 'Caixa não encontrada.'}
        </div>
      </div>
    )
  }

  const clientesUnicos = new Set(caixa.ordens.map((o) => o.cliente_nome).filter(Boolean)).size

  // Clientes distintos das OS ativas — usado para decidir se o avanço do Recebido
  // precisa perguntar qual cliente é o "principal" (caixa multi-cliente).
  const clientesDistintos = Array.from(
    new Map(
      caixa.ordens.filter((o) => faseAtiva(o.fase)).map((o) => [o.cliente, { id: o.cliente, nome: o.cliente_nome ?? '—' }]),
    ).values(),
  )

  // Progresso do laboratório (só faz sentido com a caixa em fase 5) — OS ativas apenas,
  // as terminais/canceladas não contam como pendência.
  // A OS cancelada continua vinculada (e' o rastro), mas sai da lista: uma caixa
  // que segue viva com um aparelho cancelado no meio confunde quem opera.
  const ordensCanceladas = caixa.ordens.filter((o) => faseCancelada(o.fase))
  const ordensVisiveis = caixa.ordens.filter((o) => !faseCancelada(o.fase))
  const podeSeparar = podeSepararCaixa(user, caixa.fase)
  const ordensSeparaveis = podeSeparar ? caixa.ordens.filter((o) => faseAtiva(o.fase)) : []
  const marcadas = ordensSeparaveis.filter((o) => selecionadas.has(o.id))
  const ficam = ordensSeparaveis.filter((o) => !selecionadas.has(o.id))
  const ordensAtivasLab = caixa.fase === 5 ? caixa.ordens.filter((o) => faseAtiva(o.fase)) : []
  const prontosLab = ordensAtivasLab.filter((o) => o.desfecho_lab === 'concluido' || o.desfecho_lab === 'sem_conserto' || o.desfecho_lab === 'liberado').length
  const pendentesLab = ordensAtivasLab.filter((o) => o.desfecho_lab === 'pendente').length
  const transicaoCaixa = caixa.fase != null ? TRANSICOES[caixa.fase] : undefined
  // Quem move a caixa é a função responsável pela fase ATUAL dela (Admin sempre pode) —
  // espelha exige_funcao_da_fase no backend, não podeAbrirOS (Expedição/Admin).
  const podeAvancar = podeAvancarCaixa(user, caixa.fase)
  const podeCancelar = podeCancelarCaixa(user, caixa.fase)

  // A janela de correcao da nota vai do Financeiro (10) ate Preparando Retorno (7).
  // Comparacao por POSICAO, nunca por ID: o 10 e' maior que o 7 mas vem antes dele.
  const posCaixa = posicaoFase(caixa.fase)
  const naJanelaDaNota = posCaixa >= posicaoFase(10) && posCaixa <= posicaoFase(7)

  return (
    <PageContainer>
      {/* Cabeçalho */}
      <div>
        <Link to="/app/caixas" className="text-sm text-conteudo-muted hover:text-conteudo flex items-center gap-1 mb-3">
          ← Caixas
        </Link>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-conteudo-heading">Caixa #{caixa.id}</h1>
            <p className="text-sm text-conteudo-muted mt-1 flex flex-wrap items-center gap-2">
              <span>
                {formatData(caixa.data)} · {caixa.total_os} OS ·{' '}
                {caixa.cliente_principal_nome ?? `${clientesUnicos} cliente${clientesUnicos !== 1 ? 's' : ''}`}
              </span>
              {caixa.outros_clientes && caixa.outros_clientes > 0 ? (
                <span className="text-xs text-conteudo-muted">
                  +{caixa.outros_clientes} outro{caixa.outros_clientes > 1 ? 's' : ''}
                </span>
              ) : null}
              {caixa.fase === 5 && (
                <span className={cn('text-xs px-2 py-0.5 rounded-full',
                  pendentesLab === 0 ? 'bg-tint-success text-on-tint-success' : 'bg-tint-warning text-on-tint-warning')}>
                  {prontosLab}/{ordensAtivasLab.length} prontos
                </span>
              )}
            </p>
          </div>
          {(podeAvancar || podeCancelar) && caixa.fase != null && (
            <div className="flex gap-2 flex-wrap">
              {podeAvancar && (
                <Button
                  onClick={clicarAvancarCaixa}
                  disabled={pendentesLab > 0 || avancandoCaixa}
                >
                  {avancandoCaixa
                    ? 'Avançando…'
                    : `Avançar caixa${transicaoCaixa ? ` — ${transicaoCaixa.rotulo}` : ''}`}
                </Button>
              )}
              {podeCancelar && (
                <Button
                  variant="danger"
                  onClick={() => {
                    setMotivoCancelar('')
                    setErroCancelar('')
                    setCancelarCaixaAberto(true)
                  }}
                >
                  Cancelar caixa
                </Button>
              )}
            </div>
          )}
          {podeEscrever && (caixa.fase == null || caixa.fase === 8) && (
            <Button
              variant="secondary"
              onClick={() => {
                setErroReabrir('')
                setReabrirAberto(true)
              }}
            >
              Reabrir como nova caixa
            </Button>
          )}
        </div>
        {erroAcao && (
          <div className="mt-3 rounded-lg bg-tint-danger border border-danger/20 px-3 py-2.5 text-sm text-on-tint-danger">
            {erroAcao}
          </div>
        )}
      </div>

      <DetailGrid>
        <DetailMain>
          {/* Ações do lote */}
          {(podeEscrever || (naJanelaDaNota && podeAnexarNF)) && (
            <div className="flex gap-2 flex-wrap">
              {podeEscrever && <Button onClick={abrirPicker}>Abrir OS</Button>}
              {marcadas.length > 0 && (
                <Button
                  variant="secondary"
                  disabled={ficam.length === 0}
                  title={ficam.length === 0 ? 'A caixa original precisa ficar com pelo menos uma OS' : undefined}
                  onClick={() => {
                    setErroSeparar('')
                    setSepararAberto(true)
                  }}
                >
                  {`Separar em caixa nova (${marcadas.length})`}
                </Button>
              )}
              {naJanelaDaNota && podeAnexarNF && (
                <Button variant="secondary" onClick={() => setNotaFiscalAberta(true)}>
                  Anexar nota fiscal
                </Button>
              )}
            </div>
          )}

          {/* Notas fiscais da caixa */}
          {(caixa.notas_fiscais.length > 0 || naJanelaDaNota) && (
            <section className="space-y-3">
              <h2 className="text-sm font-semibold text-conteudo-muted uppercase tracking-wide">
                Notas fiscais ({caixa.notas_fiscais.length})
              </h2>
              {caixa.notas_fiscais.length === 0 ? (
                <p className="text-sm text-conteudo-muted">Nenhuma nota fiscal anexada ainda.</p>
              ) : (
                <ul className="space-y-2">
                  {caixa.notas_fiscais.map((nf) => (
                    <li key={nf.id} className="flex items-center justify-between gap-3 rounded-lg border border-borda px-3 py-2">
                      <span className="text-sm text-conteudo">NF {nf.numero}</span>
                      <div className="flex items-center gap-3">
                        <button onClick={() => caixasApi.baixarNotaFiscalCaixa(caixa.id, nf.id, nf.numero, 'pdf')}
                                className="text-xs font-semibold text-conteudo-link hover:underline">
                          Baixar PDF
                        </button>
                        <button onClick={() => caixasApi.baixarNotaFiscalCaixa(caixa.id, nf.id, nf.numero, 'xml')}
                                className="text-xs font-semibold text-conteudo-link hover:underline">
                          Baixar XML
                        </button>
                        {naJanelaDaNota && podeAnexarNF && (
                          removendoNota === nf.id ? (
                            <>
                              <button onClick={() => onRemoverNota(nf.id)}
                                      className="text-xs font-semibold text-on-tint-danger hover:underline">
                                Confirmar
                              </button>
                              <button onClick={() => setRemovendoNota(null)}
                                      className="text-xs font-semibold text-conteudo-muted hover:underline">
                                Cancelar
                              </button>
                            </>
                          ) : (
                            <button aria-label={`Remover nota ${nf.numero}`}
                                    onClick={() => setRemovendoNota(nf.id)}
                                    className="text-xs font-semibold text-on-tint-danger hover:underline">
                              Remover
                            </button>
                          )
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}

          {/* Tabela de OS vinculadas */}
          <section className="space-y-3">
            <h2 className="text-sm font-semibold text-conteudo-muted uppercase tracking-wide">
              Ordens de serviço ({ordensVisiveis.length})
            </h2>
            {ordensVisiveis.length === 0 ? (
              <p className="text-sm text-conteudo-muted">Nenhuma OS vinculada.</p>
            ) : (
              <Table head={
                <>
                  {podeSeparar && <TH><span className="sr-only">Selecionar</span></TH>}
                  <TH>OS</TH>
                  <TH>Cliente</TH>
                  <TH>Equipamento</TH>
                  <TH>Fase</TH>
                  {(podeEscrever || podeSemConserto) && <TH>Ações</TH>}
                </>
              }>
                {ordensVisiveis.map((o) => (
                  <tr key={o.id} className="hover:bg-surface-elevated transition-colors">
                    {podeSeparar && (
                      <TD>
                        {faseAtiva(o.fase) && (
                          <input
                            type="checkbox"
                            aria-label={`Selecionar OS #${o.id}`}
                            checked={selecionadas.has(o.id)}
                            onChange={() => alternarSelecao(o.id)}
                            className="h-4 w-4 accent-action cursor-pointer"
                          />
                        )}
                      </TD>
                    )}
                    <TD>
                      <Link to={`/app/ordens/${o.id}`} className="font-semibold text-conteudo-link hover:underline">
                        #{o.id}
                      </Link>
                    </TD>
                    <TD>{o.cliente_nome ?? '—'}</TD>
                    <TD>
                      <span>
                        {o.equipamento_descricao ?? '—'}
                        {o.equipamento_serie && (
                          <span className="text-conteudo-muted ml-1 text-xs">· {o.equipamento_serie}</span>
                        )}
                      </span>
                    </TD>
                    <TD>
                      {o.fase_descricao ? (
                        <span className="inline-flex items-center gap-1.5">
                          <span className="w-2 h-2 rounded-full" style={{ background: `#${o.fase_cor}` }} />
                          {o.fase_descricao}
                        </span>
                      ) : '—'}
                    </TD>
                    {(podeEscrever || podeSemConserto) && (
                      <TD>
                        <div className="flex gap-2">
                          {caixa.fase === 5 && o.desfecho_lab === 'pendente' && podeSemConserto && (
                            <Button
                              variant="secondary"
                              onClick={() => setSemConsertoOsId(o.id)}
                            >
                              Sem conserto
                            </Button>
                          )}
                          {podeEscrever && (
                            <>
                              <Button
                                variant="ghost"
                                onClick={() => {
                                  setCaixaDestino('')
                                  setErroMover('')
                                  setMoverOsId(o.id)
                                }}
                              >
                                Mover
                              </Button>
                            </>
                          )}
                        </div>
                      </TD>
                    )}
                  </tr>
                ))}
              </Table>
            )}
            {ordensCanceladas.length > 0 && (
              <details className="text-sm text-conteudo-muted">
                <summary className="cursor-pointer select-none hover:text-conteudo-muted">
                  {ordensCanceladas.length === 1
                    ? '1 OS cancelada'
                    : `${ordensCanceladas.length} OS canceladas`}
                </summary>
                <ul className="mt-2 space-y-1 pl-4">
                  {ordensCanceladas.map((o) => (
                    <li key={o.id} className="flex gap-2 line-through">
                      <Link to={`/app/ordens/${o.id}`} className="hover:text-conteudo">#{o.id}</Link>
                      <span>
                        {o.equipamento_descricao ?? '—'}
                        {o.equipamento_serie && ` · ${o.equipamento_serie}`}
                      </span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </section>
        </DetailMain>

        <DetailAside>
          {/* Obs editável */}
          {podeEscrever && (
            <section className="rounded-xl bg-surface border border-borda p-5">
              <form onSubmit={salvarObs} className="flex gap-3 items-end">
                <div className="flex-1">
                  <Input
                    id="obs-caixa"
                    label="Descrição / origem"
                    value={obs}
                    onChange={(e) => setObs(e.target.value)}
                    placeholder="Ex.: Lote Cuiabá"
                  />
                </div>
                <Button type="submit" variant="secondary" disabled={salvandoObs}>
                  {salvandoObs ? 'Salvando…' : 'Salvar'}
                </Button>
              </form>
              {erroObs && <p className="mt-2 text-sm text-on-tint-danger">{erroObs}</p>}
            </section>
          )}

          {!podeEscrever && caixa.obs && (
            <section className="rounded-xl bg-surface border border-borda p-5">
              <p className="text-xs font-semibold text-conteudo-muted uppercase tracking-wide mb-1">Descrição</p>
              <p className="text-sm text-conteudo">{caixa.obs}</p>
            </section>
          )}

          {/* Resumo */}
          <section className="rounded-xl bg-surface border border-borda p-5">
            <p className="text-xs font-semibold text-conteudo-muted uppercase tracking-wide mb-2">Resumo</p>
            <dl className="space-y-1 text-sm text-conteudo">
              <div className="flex justify-between"><dt>Data</dt><dd className="text-conteudo-heading">{formatData(caixa.data)}</dd></div>
              <div className="flex justify-between"><dt>OS</dt><dd className="text-conteudo-heading">{caixa.total_os}</dd></div>
              <div className="flex justify-between"><dt>Clientes</dt><dd className="text-conteudo-heading">{clientesUnicos}</dd></div>
            </dl>
          </section>

          {/* Proposta do CRM — so aparece quando a caixa tem numero E a proposta existe aqui */}
          <PropostaCaixaCard caixaId={caixaId} numeroProposta={caixa.numero_proposta}
            fase={caixa.fase} onTrocada={carregar} />
        </DetailAside>
      </DetailGrid>

      {/* Modal: Avançar caixa (fases que pedem código de retorno, ex.: fase 7) */}
      {avancarCaixaAberto && transicaoCaixa && (
        <AvancarCaixaModal
          id={caixaId}
          rotulo={transicaoCaixa.rotulo}
          onClose={() => setAvancarCaixaAberto(false)}
          onConcluido={() => {
            setAvancarCaixaAberto(false)
            carregar()
          }}
        />
      )}

      {/* Modal: Cliente principal (avanço do Recebido com múltiplos clientes na caixa) */}
      {principalAberto && (
        <ClientePrincipalModal
          clientes={clientesDistintos}
          onConfirmar={confirmarPrincipal}
          onClose={() => setPrincipalAberto(false)}
        />
      )}

      {/* Modal: Cancelar caixa */}
      {cancelarCaixaAberto && (
        <Modal
          open
          onClose={() => setCancelarCaixaAberto(false)}
          title={`Cancelar caixa #${caixa.id}`}
          footer={
            <>
              <Button variant="secondary" onClick={() => setCancelarCaixaAberto(false)}>Voltar</Button>
              <Button variant="danger" type="submit" form="form-cancelar-caixa" disabled={cancelandoCaixa}>
                {cancelandoCaixa ? 'Cancelando…' : 'Cancelar caixa'}
              </Button>
            </>
          }
        >
          <form id="form-cancelar-caixa" onSubmit={confirmarCancelarCaixa} className="space-y-4">
            <div>
              <label htmlFor="motivo-cancelar-caixa" className="block text-xs font-semibold text-conteudo-muted mb-1.5 uppercase tracking-wide">Motivo</label>
              <textarea
                id="motivo-cancelar-caixa"
                value={motivoCancelar}
                onChange={(e) => setMotivoCancelar(e.target.value)}
                rows={3}
                className="w-full px-3 py-2 text-sm rounded-lg border border-borda-strong bg-surface text-conteudo focus:outline-none focus-visible:ring-2 focus-visible:ring-action"
              />
            </div>
            {erroCancelar && <p className="text-sm text-on-tint-danger">{erroCancelar}</p>}
          </form>
        </Modal>
      )}

      {/* Modal: Reabrir caixa */}
      {reabrirAberto && (
        <Modal
          open
          onClose={() => setReabrirAberto(false)}
          title={`Reabrir caixa #${caixa.id}`}
          footer={
            <>
              <Button variant="secondary" onClick={() => setReabrirAberto(false)}>Voltar</Button>
              <Button onClick={confirmarReabrir} disabled={reabrindo}>
                {reabrindo ? 'Reabrindo…' : 'Criar caixa nova'}
              </Button>
            </>
          }
        >
          <div className="space-y-3 text-sm text-conteudo">
            <p>
              Cria uma <strong>caixa nova</strong>, no Recebido, com os mesmos aparelhos desta e uma OS
              nova para cada um. A caixa #{caixa.id} continua como está, para o histórico.
            </p>
            <p className="text-conteudo-muted">
              A OS nova traz o material que veio junto, as fotos, o tipo de serviço, a condição de
              chegada, pilhas, bocais e observações. Calibração, certificado, nota fiscal, aceite e pagamento começam do zero.
              OS cancelada sozinha (aberta por engano) não volta.
            </p>
            {erroReabrir && <p className="text-on-tint-danger">{erroReabrir}</p>}
          </div>
        </Modal>
      )}

      {/* Modal: Sem conserto (por OS, fase 5) */}
      {semConsertoOsId !== null && (
        <SemConsertoModal
          osId={semConsertoOsId}
          onClose={() => setSemConsertoOsId(null)}
          onConcluido={() => {
            setSemConsertoOsId(null)
            carregar()
          }}
        />
      )}

      {/* Modal: Anexar nota fiscal da caixa (janela Financeiro..Preparando Retorno) */}
      {notaFiscalAberta && (
        <NotaFiscalCaixaModal
          caixaId={caixaId}
          onClose={() => setNotaFiscalAberta(false)}
          onEnviado={() => {
            setNotaFiscalAberta(false)
            carregar()
          }}
        />
      )}

      {/* Modal: Separar OS marcadas em caixa nova */}
      {separarAberto && (
        <Modal
          open
          onClose={() => setSepararAberto(false)}
          title="Separar em caixa nova"
          footer={
            <>
              <Button variant="secondary" onClick={() => setSepararAberto(false)}>Cancelar</Button>
              <Button onClick={confirmarSeparar} disabled={separando}>
                {separando ? 'Separando…' : 'Separar'}
              </Button>
            </>
          }
        >
          <div className="space-y-4 text-sm">
            <p className="text-conteudo-muted">
              As OS marcadas vão para uma caixa nova, já em {caixa.fase_descricao ?? 'esta fase'},
              levando calibração, certificado e fotos — sem refazer as etapas anteriores.
            </p>
            <div>
              <p className="font-semibold text-conteudo mb-1">Vão para a caixa nova</p>
              <ul className="space-y-0.5">
                {marcadas.map((o) => (
                  <li key={o.id}>#{o.id} · {o.cliente_nome ?? '—'} · {o.equipamento_serie ?? '—'}</li>
                ))}
              </ul>
            </div>
            <div>
              <p className="font-semibold text-conteudo mb-1">Ficam na caixa #{caixa.id}</p>
              <ul className="space-y-0.5">
                {ficam.map((o) => (
                  <li key={o.id}>#{o.id} · {o.cliente_nome ?? '—'} · {o.equipamento_serie ?? '—'}</li>
                ))}
              </ul>
            </div>
            {caixa.fase != null && posicaoFase(caixa.fase) >= posicaoFase(6) && (
              <div className="rounded-lg bg-tint-warning border border-warning/20 px-3 py-2.5 text-on-tint-warning">
                Depois de separar, tire os aparelhos separados do card da caixa #{caixa.id} no CRM —
                o CRM não atualiza card que já existe.
              </div>
            )}
            {erroSeparar && <p className="text-on-tint-danger">{erroSeparar}</p>}
          </div>
        </Modal>
      )}

      {/* Modal: Mover OS para outra caixa */}
      {moverOsId !== null && (
        <Modal
          open
          onClose={() => setMoverOsId(null)}
          title={`Mover OS #${moverOsId} para outra caixa`}
          footer={
            <>
              <Button variant="secondary" onClick={() => setMoverOsId(null)}>Cancelar</Button>
              <Button type="submit" form="form-mover-os" disabled={movendo || !caixaDestino}>
                {movendo ? 'Movendo…' : 'Mover'}
              </Button>
            </>
          }
        >
          <form id="form-mover-os" onSubmit={confirmarMover} className="space-y-4">
            <Input
              id="caixa-destino"
              label="Número da caixa destino"
              type="number"
              min={1}
              value={caixaDestino}
              onChange={(e) => setCaixaDestino(e.target.value)}
              placeholder="Ex.: 7"
              required
            />
            {erroMover && (
              <p className="text-sm text-on-tint-danger">{erroMover}</p>
            )}
          </form>
        </Modal>
      )}

      {/* Modal: Picker de equipamento para "Abrir OS" */}
      {pickerAberto && !equipSelecionado && (
        <Modal
          open
          onClose={() => setPickerAberto(false)}
          title="Selecionar aparelho"
        >
          <div className="space-y-4">
            <form onSubmit={onPickerBuscar} className="flex gap-2 items-end">
              <div className="flex-1">
                <Input
                  id="picker-q"
                  label="Buscar aparelho"
                  value={pickerQ}
                  onChange={(e) => setPickerQ(e.target.value)}
                  placeholder="Série, cliente, modelo…"
                />
              </div>
              <Button type="submit" variant="secondary" disabled={pickerCarregando}>
                {pickerCarregando ? <Spinner className="w-4 h-4" /> : 'Buscar'}
              </Button>
            </form>
            {pickerErro && <p className="text-sm text-on-tint-danger">{pickerErro}</p>}
            {pickerResultados.length > 0 && (
              <ul className="divide-y divide-borda rounded-lg border border-borda overflow-hidden">
                {pickerResultados.map((eq) => (
                  <li key={eq.id}>
                    <button
                      type="button"
                      className="w-full text-left px-4 py-3 text-sm hover:bg-surface-elevated transition-colors"
                      onClick={() => setEquipSelecionado(eq)}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <span className="font-semibold text-conteudo">
                            {eq.equipamento_descricao ?? 'Equipamento desconhecido'}
                          </span>
                          {eq.serie && <span className="text-conteudo-muted ml-2">· {eq.serie}</span>}
                          {eq.cliente_nome && (
                            <span className="block text-xs text-conteudo-muted mt-0.5">{eq.cliente_nome}</span>
                          )}
                        </div>
                        {(() => {
                          const s = STATUS_CALIBRACAO[eq.status_calibracao] ?? STATUS_CALIBRACAO.sem_data
                          return (
                            <div className="shrink-0 text-right">
                              <Badge tone={s.tone}>{s.label}</Badge>
                              {eq.prox_calibragem && (
                                <span className="block text-xs text-conteudo-muted mt-1">próx.: {formatData(eq.prox_calibragem)}</span>
                              )}
                            </div>
                          )
                        })()}
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {pickerResultados.length === 0 && !pickerCarregando && pickerQ && !pickerErro && (
              <p className="text-sm text-conteudo-muted">Nenhum aparelho encontrado.</p>
            )}
          </div>
        </Modal>
      )}

      {/* AbrirOSModal: após selecionar equipamento no picker */}
      {equipSelecionado && (
        <AbrirOSModal
          equipamentoClienteId={equipSelecionado.id}
          osAtual={equipSelecionado.os_atual}
          onClose={() => {
            setEquipSelecionado(null)
            setPickerAberto(false)
          }}
          caixa={caixaId}
          onAberta={() => {
            setEquipSelecionado(null)
            setPickerAberto(false)
            carregar()
          }}
        />
      )}
    </PageContainer>
  )
}
