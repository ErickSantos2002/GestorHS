import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

vi.mock('../auth/AuthContext', () => ({
  useAuth: () => ({
    user: { nome: 'Erick Santos', email: 'erick@exemplo.com', funcao: 'Administrador' },
    logout: vi.fn(),
  }),
}))

import { MainLayout } from './MainLayout'

let computador = false
const alternar = () => fireEvent.click(screen.getByRole('button', { name: 'Alternar menu' }))
const painel = () => screen.getByRole('complementary', { hidden: true })

describe('MainLayout no celular', () => {
  beforeEach(() => {
    computador = false
    vi.stubGlobal('matchMedia', () => ({ matches: computador }))
    render(
      <MemoryRouter>
        <MainLayout>conteudo</MainLayout>
      </MemoryRouter>,
    )
  })
  afterEach(() => vi.unstubAllGlobals())

  it('gaveta fechada fica fora do foco', () => {
    expect(painel()).toHaveClass('invisible', 'md:visible')
    alternar()
    expect(painel()).not.toHaveClass('invisible')
  })

  it('com o menu recolhido no computador, a gaveta ainda mostra os nomes', () => {
    computador = true
    alternar()
    expect(screen.queryByText('Ordens')).toBeNull()
    computador = false
    alternar()
    expect(screen.getByText('Ordens')).toBeInTheDocument()
  })

  it.each([
    ['Escape', () => fireEvent.keyDown(document, { key: 'Escape' })],
    ['clique no fundo', () => fireEvent.click(screen.getByRole('button', { name: 'Fechar menu' }))],
    ['clique num item', () => fireEvent.click(screen.getByText('Ordens'))],
  ])('%s fecha a gaveta', (_nome, fechar) => {
    alternar()
    fechar()
    expect(painel()).toHaveClass('invisible')
    expect(screen.queryByRole('button', { name: 'Fechar menu' })).toBeNull()
  })
})
