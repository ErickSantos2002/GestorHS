import { render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { HistoricoCadastro } from './HistoricoCadastro'
import type { RegistroHistorico } from './historico'

describe('HistoricoCadastro', () => {
  it('mostra o bloco ENDERECO com antes e depois e as demais alteracoes', async () => {
    const regs: RegistroHistorico[] = [{
      id: 1, acao: 'alterado', quando: '2026-11-25T13:30:00', usuario_nome: 'Ana', origem: 'tela',
      alteracoes: { endereco: ['Rua A', 'Av B'], telefones: ['111', '222'] },
    }]
    render(<HistoricoCadastro carregar={() => Promise.resolve(regs)} atual={{ endereco: 'Av B' }} />)
    expect(await screen.findByText('ENDEREÇO')).toBeInTheDocument()
    expect(screen.getByText('Rua A')).toBeInTheDocument()
    expect(screen.getByText('Av B')).toBeInTheDocument()
    expect(screen.getByText('Telefones: 111 → 222')).toBeInTheDocument()
    expect(screen.getByText(/25\/11\/2026 10:30/)).toBeInTheDocument()
  })

  it('lista vazia mostra a mensagem', async () => {
    render(<HistoricoCadastro carregar={() => Promise.resolve([])} atual={{}} />)
    await waitFor(() =>
      expect(screen.getByText('Nenhuma alteração registrada desde a ativação do histórico.')).toBeInTheDocument())
  })
})
