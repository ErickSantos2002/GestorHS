import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Table, TH, TD } from '../../components/ui/Table'
import { Button } from '../../components/ui/Button'
import { Badge } from '../../components/ui/Badge'
import { Spinner } from '../../components/ui/Spinner'
import { SearchBar } from '../../components/ui/SearchBar'
import { PaginationOffset } from '../../components/ui/Pagination'
import { PageContainer } from '../../components/ui/Page'
import { Drawer } from '../../components/ui/Drawer'
import { Modal } from '../../components/ui/Modal'
import { HistoricoCadastro } from '../historico/HistoricoCadastro'
import { IconButton, IconButtonGroup } from '../../components/ui/IconButton'
import { IconBan, IconClock, IconPencil, IconRestore, IconUser } from '../../components/ui/icons'
import { ApiError } from '../../lib/api'
import { formatarDocumento } from '../../lib/documento'
import { cn } from '../../lib/utils'
import { useAuth } from '../../auth/AuthContext'
import { podeGerenciarEmpresas, podeTransformarEmpresaEmCliente } from '../../auth/roles'
import { empresasApi, rotuloTiny, type Empresa } from './api'
import { EmpresaModal } from './EmpresaModal'

const LIMITE = 25

export function EmpresasPage() {
  const { user } = useAuth()
  const podeEditar = podeGerenciarEmpresas(user)
  const podeTransformar = podeTransformarEmpresaEmCliente(user)
  const navigate = useNavigate()
  const [transformando, setTransformando] = useState<Empresa | null>(null)
  const [erroTransformar, setErroTransformar] = useState('')
  const [salvandoTransformar, setSalvandoTransformar] = useState(false)
  const [termo, setTermo] = useState('')
  const [busca, setBusca] = useState('')
  const [offset, setOffset] = useState(0)
  const [itens, setItens] = useState<Empresa[] | null>(null)
  const [total, setTotal] = useState(0)
  const [erro, setErro] = useState('')
  const [recarga, setRecarga] = useState(0)
  const [modal, setModal] = useState<{ empresa: Empresa | null } | null>(null)
  const [historico, setHistorico] = useState<Empresa | null>(null)
  const [soErroTiny, setSoErroTiny] = useState(false)
  // Empresa com reenvio em andamento: dois syncs simultaneos da mesma empresa
  // criariam dois contatos no Tiny.
  const [enviando, setEnviando] = useState<number | null>(null)

  useEffect(() => {
    let vivo = true
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setItens(null)
    setErro('')
    empresasApi.listar({ q: busca || undefined, tiny_status: soErroTiny ? 'erro' : undefined, offset, limit: LIMITE })
      .then((p) => { if (vivo) { setItens(p.items); setTotal(p.total) } })
      .catch((e) => { if (vivo) { setErro(e instanceof ApiError ? e.message : 'Falha ao carregar'); setItens([]) } })
    return () => { vivo = false }
  }, [busca, offset, recarga, soErroTiny])

  function onBuscar(e: FormEvent) {
    e.preventDefault()
    setOffset(0)
    setBusca(termo.trim())
  }

  async function alternarAtivo(emp: Empresa) {
    try {
      await (emp.ativo ? empresasApi.desativar(emp.id) : empresasApi.reativar(emp.id))
      setRecarga((n) => n + 1)
    } catch (e) {
      setErro(e instanceof ApiError ? e.message : 'Falha ao alterar a empresa')
    }
  }

  async function reenviarTiny(emp: Empresa) {
    if (enviando === emp.id) return
    setEnviando(emp.id)
    try {
      await empresasApi.reenviarTiny(emp.id)
      setRecarga((n) => n + 1)
    } catch (e) {
      setErro(e instanceof ApiError ? e.message : 'Falha ao reenviar ao Tiny')
    } finally {
      setEnviando(null)
    }
  }

  async function confirmarTransformar() {
    if (!transformando || salvandoTransformar) return
    setSalvandoTransformar(true)
    setErroTransformar('')
    try {
      const { cliente_id } = await empresasApi.transformarEmCliente(transformando.id)
      navigate(`/app/clientes/${cliente_id}`)
    } catch (e) {
      setErroTransformar(e instanceof ApiError ? e.message : 'Falha ao transformar em cliente')
    } finally {
      setSalvandoTransformar(false)
    }
  }

  return (
    <PageContainer>
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-extrabold text-conteudo-heading">Empresas</h1>
        {podeEditar && <Button onClick={() => setModal({ empresa: null })}>Nova empresa</Button>}
      </div>
      <p className="text-sm text-conteudo-muted">Filiais com os dados cadastrais. Os aparelhos das propostas vêm do cliente matriz.</p>
      <SearchBar value={termo} onChange={setTermo} onSubmit={onBuscar} placeholder="Buscar por nome, CNPJ, CPF ou município" />
      <label className="flex items-center gap-2 text-sm text-conteudo cursor-pointer">
        <input type="checkbox" checked={soErroTiny}
          onChange={(e) => { setOffset(0); setSoErroTiny(e.target.checked) }}
          className="h-4 w-4 accent-action" />
        Só com erro no Tiny
      </label>
      {erro && <div className="rounded-lg bg-tint-danger border border-danger/20 px-3 py-2.5 text-sm text-on-tint-danger">{erro}</div>}
      {itens === null ? (
        <div className="flex justify-center py-12"><Spinner className="w-8 h-8" /></div>
      ) : itens.length === 0 ? (
        <p className="text-sm text-conteudo-muted">Nenhuma empresa encontrada.</p>
      ) : (
        <Table
          head={<><TH>Nome</TH><TH>CNPJ / CPF</TH><TH>Matriz</TH><TH>Município/UF</TH><TH>Ativo</TH><TH>Tiny</TH><TH>Ações</TH></>}
          footer={<PaginationOffset offset={offset} limit={LIMITE} total={total} onOffsetChange={setOffset} itemLabel="empresas" />}
        >
          {itens.map((emp) => (
            <tr key={emp.id} className="hover:bg-surface-elevated transition-colors">
              <TD>{emp.nome}</TD>
              <TD>{formatarDocumento(emp.cgc || emp.cpf) || '—'}</TD>
              <TD>
                {emp.cliente != null
                  ? <Link to={`/app/clientes/${emp.cliente}`} className="text-conteudo-link hover:underline">{emp.matriz_nome ?? `Cliente #${emp.cliente}`}</Link>
                  : '—'}
              </TD>
              <TD>{[emp.municipio, emp.estado].filter(Boolean).join(' / ') || '—'}</TD>
              <TD><Badge tone={emp.ativo ? 'success' : 'neutral'}>{emp.ativo ? 'Ativa' : 'Inativa'}</Badge></TD>
              <TD>
                <span className={cn('text-xs', emp.tiny_status === 'erro' && 'font-semibold text-on-tint-danger')}
                  title={emp.tiny_erro ?? undefined}>
                  {rotuloTiny(emp)}
                </span>
                {emp.tiny_id != null && (
                  <span className="block text-xs text-conteudo-muted">{emp.tiny_id}</span>
                )}
              </TD>
              <TD>
                <IconButtonGroup>
                  <IconButton label={podeEditar ? 'Editar' : 'Ver'} tone={podeEditar ? 'editar' : 'ver'} onClick={() => setModal({ empresa: emp })}>
                    <IconPencil className="w-4 h-4" />
                  </IconButton>
                  <IconButton label="Histórico" tone="historico" onClick={() => setHistorico(emp)}>
                    <IconClock className="w-4 h-4" />
                  </IconButton>
                  {podeEditar && (
                    <IconButton label={emp.ativo ? 'Desativar' : 'Reativar'} tone={emp.ativo ? 'excluir' : 'ok'} onClick={() => void alternarAtivo(emp)}>
                      {emp.ativo ? <IconBan className="w-4 h-4" /> : <IconRestore className="w-4 h-4" />}
                    </IconButton>
                  )}
                  {podeTransformar && (
                    <IconButton label="Transformar em cliente" tone="ok"
                      onClick={() => { setErroTransformar(''); setTransformando(emp) }}>
                      <IconUser className="w-4 h-4" />
                    </IconButton>
                  )}
                  {podeEditar && (emp.tiny_status === 'erro' || emp.tiny_status === 'pendente') && (
                    <IconButton label="Reenviar ao Tiny" tone="baixar" disabled={enviando === emp.id}
                      onClick={() => void reenviarTiny(emp)}>
                      <IconRestore className="w-4 h-4" />
                    </IconButton>
                  )}
                </IconButtonGroup>
              </TD>
            </tr>
          ))}
        </Table>
      )}
      <Drawer open={historico != null} onClose={() => setHistorico(null)} title={`Histórico — ${historico?.nome ?? ''}`}>
        {historico && <HistoricoEmpresa empresa={historico} />}
      </Drawer>
      <Modal open={transformando != null} onClose={() => setTransformando(null)}
        title={`Transformar em cliente — ${transformando?.nome ?? ''}`}
        footer={<>
          <Button variant="secondary" type="button" onClick={() => setTransformando(null)} disabled={salvandoTransformar}>Cancelar</Button>
          <Button type="button" onClick={() => void confirmarTransformar()} disabled={salvandoTransformar}>
            {salvandoTransformar ? 'Transformando…' : 'Transformar'}
          </Button>
        </>}>
        <div className="space-y-3 text-sm text-conteudo">
          <p>Use quando esta filial passou a ter aparelhos próprios. É criado um <strong>Cliente</strong> com
            o mesmo documento e os mesmos dados (endereço, contato e Tiny).</p>
          <p>A empresa deixa de existir. As propostas dela continuam com o mesmo PDF; as que
            eram faturadas por ela passam a ser faturadas pelo cliente novo.</p>
          {transformando?.matriz_nome && (
            <p>Os aparelhos de <strong>{transformando.matriz_nome}</strong> (a matriz) continuam lá.</p>
          )}
          {erroTransformar && (
            <div className="rounded-lg bg-tint-danger border border-danger/20 px-3 py-2.5 text-on-tint-danger">{erroTransformar}</div>
          )}
        </div>
      </Modal>
      {modal && (
        <EmpresaModal empresa={modal.empresa} onClose={() => setModal(null)}
          onSalvo={() => { setModal(null); setRecarga((n) => n + 1) }} />
      )}
    </PageContainer>
  )
}

function HistoricoEmpresa({ empresa }: { empresa: Empresa }) {
  const id = empresa.id
  const carregar = useCallback(() => empresasApi.historico(id), [id])
  return <HistoricoCadastro carregar={carregar} atual={{ ...empresa }} />
}
