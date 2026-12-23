import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Table, TH, TD } from '../../components/ui/Table'
import { Button } from '../../components/ui/Button'
import { Badge } from '../../components/ui/Badge'
import { Spinner } from '../../components/ui/Spinner'
import { SearchBar } from '../../components/ui/SearchBar'
import { PaginationOffset } from '../../components/ui/Pagination'
import { ApiError } from '../../lib/api'
import { formatarDocumento } from '../../lib/documento'
import { useAuth } from '../../auth/AuthContext'
import { podeGerenciarCadastros } from '../../auth/roles'
import { clientesApi, type ClienteListItem } from './api'
import { SeloTiny } from './SeloTiny'
import { PageContainer } from '../../components/ui/Page'
import { BotaoExportar } from '../../components/ui/BotaoExportar'
import { FiltroModelo } from '../frota/FiltroModelo'
import { comEquipamento, lerEquipamento } from '../frota/modeloNaUrl'

const LIMITE = 25

export function ClientesPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  // "Tem aparelho do modelo X": na URL para o link "ver clientes" do resumo por modelo.
  const [searchParams, setSearchParams] = useSearchParams()
  const equipamentoId = lerEquipamento(searchParams)
  const [termo, setTermo] = useState('')
  const [busca, setBusca] = useState('')
  const [offset, setOffset] = useState(0)
  const [itens, setItens] = useState<ClienteListItem[] | null>(null)
  const [total, setTotal] = useState(0)
  const [erro, setErro] = useState('')

  useEffect(() => {
    let ativo = true
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setItens(null)
    setErro('')
    clientesApi
      .listar({ q: busca || undefined, equipamento: equipamentoId, offset, limit: LIMITE })
      .then((p) => {
        if (!ativo) return
        setItens(p.items)
        setTotal(p.total)
      })
      .catch((e) => {
        if (!ativo) return
        setErro(e instanceof ApiError ? e.message : 'Falha ao carregar')
        setItens([])
      })
    return () => {
      ativo = false
    }
  }, [busca, equipamentoId, offset])

  function onModelo(equipamento: number | undefined) {
    setOffset(0)
    setSearchParams((sp) => comEquipamento(sp, equipamento))
  }

  function onBuscar(e: FormEvent) {
    e.preventDefault()
    setOffset(0)
    setBusca(termo.trim())
  }

  return (
    <PageContainer>
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-extrabold text-conteudo-heading">Clientes</h1>
        <div className="flex items-start gap-2">
          <BotaoExportar caminho="/clientes/exportar" params={{ q: busca, equipamento: equipamentoId }} nome="clientes" />
          {podeGerenciarCadastros(user) && <Button onClick={() => navigate('/app/clientes/novo')}>Novo cliente</Button>}
        </div>
      </div>

      <SearchBar
        value={termo}
        onChange={setTermo}
        onSubmit={onBuscar}
        placeholder="Buscar por nome, CNPJ, CPF, município ou série do aparelho"
        antes={
          <div className="w-48">
            <FiltroModelo id="tem-aparelho" label="Tem aparelho" valor={equipamentoId} onChange={onModelo} />
          </div>
        }
      />

      {erro && <div className="rounded-lg bg-tint-danger border border-danger/20 px-3 py-2.5 text-sm text-on-tint-danger">{erro}</div>}

      {itens === null ? (
        <div className="flex justify-center py-12"><Spinner className="w-8 h-8" /></div>
      ) : itens.length === 0 ? (
        <p className="text-sm text-conteudo-muted">Nenhum cliente encontrado.</p>
      ) : (
        <>
          <Table
            head={<><TH>Nome</TH><TH>CNPJ / CPF</TH><TH>Município/UF</TH><TH>Ativo</TH><TH>Tiny</TH></>}
            footer={<PaginationOffset offset={offset} limit={LIMITE} total={total} onOffsetChange={setOffset} itemLabel="clientes" />}
          >
            {itens.map((c) => (
              <tr key={c.id} className="hover:bg-surface-elevated transition-colors cursor-pointer" onClick={() => navigate(`/app/clientes/${c.id}`)}>
                <TD>{c.nome ?? '—'}</TD>
                <TD>{formatarDocumento(c.cgc || c.cpf) || '—'}</TD>
                <TD>{[c.municipio, c.estado].filter(Boolean).join(' / ') || '—'}</TD>
                <TD><Badge tone={c.ativo ? 'success' : 'neutral'}>{c.ativo ? 'Ativo' : 'Inativo'}</Badge></TD>
                <TD><SeloTiny tiny_id={c.tiny_id} tiny_status={c.tiny_status} tiny_erro={c.tiny_erro} /></TD>
              </tr>
            ))}
          </Table>
        </>
      )}
    </PageContainer>
  )
}
