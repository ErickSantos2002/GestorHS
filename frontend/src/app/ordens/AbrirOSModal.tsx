import { useState, useEffect, type FormEvent, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { Modal } from '../../components/ui/Modal'
import { Select } from '../../components/ui/Select'
import { Input } from '../../components/ui/Input'
import { Button } from '../../components/ui/Button'
import {
  IconOrdens,
  IconCalendar,
  IconWrench,
  IconCaixas,
  IconTag,
  IconBattery,
  IconSearch,
  IconNote,
  IconX,
  IconAlertCircle,
} from '../../components/ui/icons'
import { ApiError } from '../../lib/api'
import { ordensApi, CHECKLIST_ACESSORIOS, CONDICOES_CHEGADA, type TipoServico } from './api'
import { caixasApi, type CaixaListItem } from '../caixas/api'
import { hojeISO } from '../../lib/datas'

// Rótulo de seção com ícone sutil
function SectionLabel({ icon, children }: { icon: ReactNode; children: ReactNode }) {
  return (
    <div className="flex items-center gap-1.5 text-xs font-semibold text-conteudo-muted uppercase tracking-wide">
      <span className="text-conteudo-muted">{icon}</span>
      {children}
    </div>
  )
}

// Rótulo de campo com ícone
function FieldLabel({ htmlFor, icon, children }: { htmlFor?: string; icon: ReactNode; children: ReactNode }) {
  return (
    <label htmlFor={htmlFor} className="flex items-center gap-1.5 text-xs font-semibold text-conteudo-muted mb-1.5 uppercase tracking-wide">
      <span className="text-conteudo-muted">{icon}</span>
      {children}
    </label>
  )
}

export function AbrirOSModal({ equipamentoClienteId, osAtual, onClose, caixa, onAberta }: {
  equipamentoClienteId: number
  osAtual: number | null
  onClose: () => void
  caixa?: number
  onAberta?: (osId: number) => void
}) {
  const navigate = useNavigate()
  const [dataChegada, setDataChegada] = useState(hojeISO())
  const [tipo, setTipo] = useState<TipoServico>('C')
  const [condicao, setCondicao] = useState('')
  const [checklist, setChecklist] = useState<number[]>([])
  const [pilhas, setPilhas] = useState('0')
  const [bocais, setBocais] = useState('0')
  const [obs, setObs] = useState('')
  const [erro, setErro] = useState('')
  const [osAtivaId, setOsAtivaId] = useState<number | null>(null)
  const [enviando, setEnviando] = useState(false)

  const caixaTravada = caixa != null
  // Desmarcada por padrao: o caminho normal e' a caixa nascer JUNTO com a OS,
  // no mesmo commit do backend. Criar a caixa antes exigia adivinhar o proximo
  // numero (o numero e' o id) e deixava caixa vazia quando alguem desistia no
  // meio do cadastro.
  const [usarCaixaExistente, setUsarCaixaExistente] = useState(false)
  const [caixaId, setCaixaId] = useState<number | null>(caixa ?? null)
  const [caixaQ, setCaixaQ] = useState('')
  const [caixaResultados, setCaixaResultados] = useState<CaixaListItem[]>([])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (caixaTravada || !caixaQ.trim()) { setCaixaResultados([]); return }
    let vivo = true
    caixasApi.listar({ q: caixaQ.trim(), limit: 8 })
      .then((r) => { if (vivo) setCaixaResultados(r.items) })
      .catch(() => { if (vivo) setCaixaResultados([]) })
    return () => { vivo = false }
  }, [caixaQ, caixaTravada])

  function toggleChecklist(id: number) {
    setChecklist((cur) => cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id])
  }

  async function submeter(e: FormEvent) {
    e.preventDefault()
    setErro('')
    setOsAtivaId(null)
    setEnviando(true)
    try {
      const os = await ordensApi.abrir({
        equipamento_cliente: equipamentoClienteId,
        tipo_servico: tipo,
        data_chegada: dataChegada || null,
        caixa: caixaTravada || usarCaixaExistente ? caixaId : null,
        condicao_chegada: condicao || null,
        checklist: checklist.length ? checklist : null,
        pilhas: Number(pilhas) || 0,
        bocais: Number(bocais) || 0,
        observacoes: obs.trim() || null,
      })
      if (onAberta) onAberta(os.id)
      else navigate(`/app/ordens/${os.id}`)
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setErro('Este aparelho já possui uma OS ativa.')
        setOsAtivaId(osAtual)
      } else {
        setErro(err instanceof ApiError ? err.message : 'Falha ao abrir OS')
      }
    } finally {
      setEnviando(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title="Abrir OS"
      size="xl"
      footer={
        <>
          <Button variant="secondary" type="button" onClick={onClose}>Cancelar</Button>
          <Button type="submit" form="form-abrir-os" disabled={enviando || (usarCaixaExistente && caixaId == null)}>
            {enviando ? 'Abrindo…' : 'Abrir OS'}
          </Button>
        </>
      }
    >
      <div>
        {/* Cabeçalho do corpo */}
        <div className="flex items-center gap-3 mb-5">
          <div className="grid place-items-center w-10 h-10 rounded-xl bg-action-tint text-action shrink-0">
            <IconOrdens className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-conteudo leading-tight">Recebimento do equipamento</p>
            <p className="text-xs text-conteudo-muted mt-0.5">Registre os dados de entrada da OS.</p>
          </div>
        </div>

        <form id="form-abrir-os" className="space-y-6" onSubmit={submeter}>
          {/* Seção: Recebimento */}
          <section className="space-y-4">
            <SectionLabel icon={<IconCaixas className="w-3.5 h-3.5" />}>Recebimento</SectionLabel>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <FieldLabel htmlFor="data-chegada" icon={<IconCalendar className="w-3.5 h-3.5" />}>Data de chegada</FieldLabel>
                <Input id="data-chegada" type="date" value={dataChegada} onChange={(e) => setDataChegada(e.target.value)} />
              </div>
              <div>
                <FieldLabel htmlFor="tipo-servico" icon={<IconWrench className="w-3.5 h-3.5" />}>Tipo de serviço</FieldLabel>
                <Select id="tipo-servico" value={tipo} onChange={(e) => setTipo(e.target.value as TipoServico)}>
                  <option value="C">Calibração</option>
                  <option value="M">Manutenção</option>
                  <option value="A">Ambas</option>
                </Select>
              </div>
            </div>

            {/* Caixa */}
            <div>
              <FieldLabel htmlFor="caixa-q" icon={<IconCaixas className="w-3.5 h-3.5" />}>
                Caixa
              </FieldLabel>
              {!caixaTravada && (
                <label className="flex items-center gap-2 text-sm text-conteudo mb-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={usarCaixaExistente}
                    onChange={(e) => { setUsarCaixaExistente(e.target.checked); setCaixaId(null); setCaixaQ('') }}
                  />
                  Essa OS vai iniciar em uma caixa existente?
                </label>
              )}
              {!caixaTravada && !usarCaixaExistente ? (
                <p className="text-sm text-conteudo-muted">
                  Uma caixa nova será criada com esta OS dentro, e receberá o próximo número disponível.
                </p>
              ) : caixaTravada ? (
                <div className="inline-flex items-center gap-2 rounded-full bg-tint-primary text-on-tint-primary border border-action-tint-border px-3 py-1.5 text-sm font-semibold">
                  <IconCaixas className="w-4 h-4" />
                  Caixa #{caixa}
                </div>
              ) : caixaId ? (
                <div className="flex items-center justify-between rounded-lg border border-borda bg-surface-elevated px-3 py-2.5 text-sm">
                  <span className="inline-flex items-center gap-2 font-semibold text-conteudo">
                    <IconCaixas className="w-4 h-4 text-action" />
                    Caixa #{caixaId}
                  </span>
                  <button
                    type="button"
                    className="inline-flex items-center gap-1 text-xs text-conteudo-muted hover:text-on-tint-danger transition-colors"
                    onClick={() => setCaixaId(null)}
                  >
                    <IconX className="w-3.5 h-3.5" /> remover
                  </button>
                </div>
              ) : (
                <div>
                  <div className="relative">
                    <span className="absolute left-3 top-1/2 -translate-y-1/2 text-conteudo-muted pointer-events-none">
                      <IconSearch className="w-4 h-4" />
                    </span>
                    <input
                      id="caixa-q"
                      value={caixaQ}
                      onChange={(e) => setCaixaQ(e.target.value)}
                      placeholder="Buscar por nº/descrição"
                      className="w-full pl-9 pr-3 py-2.5 text-sm rounded-lg border border-borda-strong bg-surface text-conteudo-heading placeholder:text-conteudo-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-action focus:border-transparent transition-colors"
                    />
                  </div>
                  {caixaResultados.length > 0 && (
                    <ul className="mt-1.5 divide-y divide-borda rounded-lg border border-borda overflow-hidden">
                      {caixaResultados.map((c) => (
                        <li key={c.id}>
                          <button
                            type="button"
                            className="w-full flex items-center gap-2.5 text-left px-3 py-2.5 text-sm hover:bg-surface-elevated transition-colors"
                            onClick={() => { setCaixaId(c.id); setCaixaResultados([]); setCaixaQ('') }}
                          >
                            <IconCaixas className="w-4 h-4 text-conteudo-muted shrink-0" />
                            <span className="min-w-0">
                              <span className="font-semibold text-conteudo">#{c.id}</span>
                              {c.obs && <span className="block text-xs text-conteudo-muted truncate">{c.obs}</span>}
                            </span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>

            {/* Condição de chegada */}
            <div>
              <FieldLabel htmlFor="condicao" icon={<IconTag className="w-3.5 h-3.5" />}>Condição de chegada</FieldLabel>
              <Select id="condicao" value={condicao} onChange={(e) => setCondicao(e.target.value)}>
                <option value="">—</option>
                {CONDICOES_CHEGADA.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
            </div>
          </section>

          {/* Seção: Acessórios */}
          <section className="space-y-4 border-t border-borda pt-5">
            <SectionLabel icon={<IconTag className="w-3.5 h-3.5" />}>Acessórios que vieram com o aparelho</SectionLabel>

            <div>
              <div className="flex flex-wrap gap-2">
                {CHECKLIST_ACESSORIOS.map((item) => {
                  const ativo = checklist.includes(item.id)
                  return (
                    <button
                      key={item.id}
                      type="button"
                      aria-pressed={ativo}
                      onClick={() => toggleChecklist(item.id)}
                      className={
                        'rounded-full px-3 py-1.5 text-sm transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-action ' +
                        (ativo
                          ? 'bg-action-tint text-action border border-action-tint-border'
                          : 'border border-borda text-conteudo-muted hover:bg-surface-elevated hover:text-conteudo')
                      }
                    >
                      {item.label}
                    </button>
                  )
                })}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <FieldLabel htmlFor="pilhas" icon={<IconBattery className="w-3.5 h-3.5" />}>Pilhas</FieldLabel>
                <Input id="pilhas" type="number" min={0} value={pilhas} onChange={(e) => setPilhas(e.target.value)} />
              </div>
              <div>
                <FieldLabel htmlFor="bocais" icon={<IconWrench className="w-3.5 h-3.5" />}>Bocais</FieldLabel>
                <Input id="bocais" type="number" min={0} value={bocais} onChange={(e) => setBocais(e.target.value)} />
              </div>
            </div>
          </section>

          {/* Seção: Observações */}
          <section className="space-y-2 border-t border-borda pt-5">
            <SectionLabel icon={<IconNote className="w-3.5 h-3.5" />}>Observações</SectionLabel>
            <textarea
              id="obs"
              value={obs}
              onChange={(e) => setObs(e.target.value)}
              rows={3}
              placeholder="Anote detalhes do recebimento (opcional)"
              className="w-full px-3 py-2.5 text-sm rounded-lg border border-borda-strong bg-surface text-conteudo-heading placeholder:text-conteudo-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-action focus:border-transparent transition-colors resize-none"
            />
          </section>

          {erro && (
            <div className="rounded-lg bg-tint-danger border border-danger/20 px-3 py-2.5 text-sm text-on-tint-danger space-y-2">
              <p className="flex items-start gap-2">
                <IconAlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
                <span>{erro}</span>
              </p>
              {osAtivaId && (
                <button
                  type="button"
                  onClick={() => navigate(`/app/ordens/${osAtivaId}`)}
                  className="ml-6 text-xs font-semibold text-conteudo-link hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-action rounded"
                >
                  Ver OS atual
                </button>
              )}
            </div>
          )}
        </form>
      </div>
    </Modal>
  )
}
