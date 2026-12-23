import { useCallback, useEffect, useState } from 'react'
import { NavLink, Outlet, useMatch, useNavigate, useOutletContext, useParams } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { ApiError } from '../../lib/api'
import { useAuth } from '../../auth/AuthContext'
import { isAdmin } from '../../auth/roles'
import { cn } from '../../lib/utils'
import { PageContainer } from '../../components/ui/Page'
import { clientesApi, type Cliente } from './api'
import { SeloTiny } from './SeloTiny'

export type ClienteCtx = { cliente: Cliente; recarregar: () => void }
// eslint-disable-next-line react-refresh/only-export-components
export function useCliente() { return useOutletContext<ClienteCtx>() }

const abaCls = ({ isActive }: { isActive: boolean }) =>
  cn('text-xs px-3 py-1.5 rounded-full font-medium transition-all',
    isActive ? 'bg-action-tint text-action' : 'text-conteudo-muted hover:text-conteudo hover:bg-surface-elevated')

export function ClienteLayout() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  // `:aparelho` tambem casa com `equipamentos/novo` (novo vira o valor do param).
  const noDetalhe = !!useMatch('/app/clientes/:id/equipamentos/:aparelho')
  const [cliente, setCliente] = useState<Cliente | null>(null)
  const [erro, setErro] = useState('')
  const [recarga, setRecarga] = useState(0)
  const recarregar = useCallback(() => setRecarga((n) => n + 1), [])

  useEffect(() => {
    let ativo = true
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setErro('')
    clientesApi.obter(Number(id))
      .then((c) => { if (ativo) setCliente(c) })
      .catch((e) => { if (ativo) setErro(e instanceof ApiError ? e.message : 'Falha ao carregar') })
    return () => { ativo = false }
  }, [id, recarga])

  async function excluir() {
    if (!window.confirm('Excluir este cliente?')) return
    setErro('')
    try {
      await clientesApi.excluir(Number(id))
      navigate('/app/clientes', { replace: true })
    } catch (e) {
      setErro(e instanceof ApiError ? e.message : 'Falha ao excluir')
    }
  }

  if (erro && !cliente) {
    return <PageContainer><div className="rounded-lg bg-tint-danger border border-danger/20 px-3 py-2.5 text-sm text-on-tint-danger">{erro}</div></PageContainer>
  }
  if (!cliente) {
    return <div className="flex justify-center py-16"><Spinner className="w-8 h-8" /></div>
  }

  return (
    <PageContainer>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-extrabold text-conteudo-heading">{cliente.nome || 'Cliente'}</h1>
          <SeloTiny tiny_id={cliente.tiny_id} tiny_status={cliente.tiny_status} tiny_erro={cliente.tiny_erro} />
        </div>
        {!noDetalhe && (
          <div className="flex gap-2">
            {isAdmin(user) && <Button variant="danger" onClick={excluir}>Excluir</Button>}
            <Button variant="secondary" onClick={() => navigate('/app/clientes')}>Voltar</Button>
          </div>
        )}
      </div>

      <div className="flex gap-2">
        <NavLink to="." end className={abaCls}>Dados</NavLink>
        <NavLink to="equipamentos" className={abaCls}>Equipamentos</NavLink>
        <NavLink to="historico" className={abaCls}>Histórico</NavLink>
      </div>

      {erro && <div className="rounded-lg bg-tint-danger border border-danger/20 px-3 py-2.5 text-sm text-on-tint-danger">{erro}</div>}

      <Outlet context={{ cliente, recarregar } satisfies ClienteCtx} />
    </PageContainer>
  )
}
