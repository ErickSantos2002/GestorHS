import { render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { HistoricoCadastro } from './HistoricoCadastro'
import type { RegistroHistorico } from './historico'

describe('HistoricoCadastro', () => {
  it('mostra o bloco ENDERECO com antes e depois e as demais alteracoes', async () => {
    const regs: RegistroHistorico[] = [{
      id: 1, acao: 'alterado', quando: '2026-11-25T13:30:00', usuario_nome: 'Ana', origem: 'tela',
      alteracoes: { endereco: ['Rua A', 'Av B'], telefones: ['111', '222'] }, absorvido_de: null,
    }]
    render(<HistoricoCadastro carregar={() => Promise.resolve(regs)} atual={{ endereco: 'Av B' }} />)
    expect(await screen.findByText('ENDEREÇO')).toBeInTheDocument()
    expect(screen.getByText('Rua A')).toBeInTheDocument()
    expect(screen.getByText('Av B')).toBeInTheDocument()
    expect(screen.getByText('Telefones: 111 → 222')).toBeInTheDocument()
    expect(screen.getByText(/25\/11\/2026 10:30/)).toBeInTheDocument()
  })

  it('selo do cadastro absorvido nas linhas que vieram dele, menos no unificado', async () => {
    const base = { quando: '2026-11-25T13:30:00', usuario_nome: 'Ana', origem: 'tela' }
    const regs: RegistroHistorico[] = [
      { ...base, id: 2, acao: 'unificado', alteracoes: { email: ['a@x', null] }, absorvido_de: 9 },
      { ...base, id: 1, acao: 'alterado', alteracoes: { email: ['b@x', 'a@x'] }, absorvido_de: 9 },
    ]
    render(<HistoricoCadastro carregar={() => Promise.resolve(regs)} atual={{}} />)
    expect(await screen.findAllByText('do cadastro absorvido #9')).toHaveLength(1)
  })

  it('lista vazia mostra a mensagem', async () => {
    render(<HistoricoCadastro carregar={() => Promise.resolve([])} atual={{}} />)
    await waitFor(() =>
      expect(screen.getByText('Nenhuma alteração registrada desde a ativação do histórico.')).toBeInTheDocument())
  })
})
