import { useCallback } from 'react'
import { HistoricoCadastro } from '../historico/HistoricoCadastro'
import { clientesApi } from './api'
import { useCliente } from './ClienteLayout'

export function ClienteHistoricoTab() {
  const { cliente } = useCliente()
  const id = cliente.id
  const carregar = useCallback(() => clientesApi.historico(id), [id])
  return <HistoricoCadastro carregar={carregar} atual={{ ...cliente }} />
}
