import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

const ERICK = { nome: 'Erick Santos', email: 'erick@exemplo.com', funcao: 'Administrador' }
let mockUser: { nome: string | null; email: string; funcao: string | null } = ERICK
vi.mock('../auth/AuthContext', () => ({ useAuth: () => ({ user: mockUser, logout: vi.fn() }) }))

import { Topbar } from './Topbar'

const onToggleTheme = vi.fn()
const montar = () =>
  render(
    <MemoryRouter>
      <Topbar dark onToggleTheme={onToggleTheme} onToggleSidebar={() => {}} />
    </MemoryRouter>,
  )
const abrirMenu = () => fireEvent.click(screen.getByRole('button', { name: 'Menu do usuário' }))

describe('Topbar', () => {
  beforeEach(() => {
    mockUser = ERICK
    onToggleTheme.mockClear()
  })

  it('mostra o nome e a funcao de quem entrou', () => {
    montar()
    expect(screen.getByText('Erick Santos')).toBeInTheDocument()
    expect(screen.getByText('Administrador')).toBeInTheDocument()
  })

  it('sem nome mostra o e-mail, e sem funcao nao deixa linha vazia', () => {
    mockUser = { nome: null, email: 'ana@exemplo.com', funcao: null }
    montar()
    expect(screen.getByText('ana@exemplo.com')).toBeInTheDocument()
    expect(screen.queryByText('null')).toBeNull()
    expect(screen.queryByTestId('usuario-funcao')).toBeNull()
  })

  it('o menu do usuario tem conta, modo escuro e sair', () => {
    montar()
    abrirMenu()
    expect(screen.getByRole('link', { name: 'Minha conta' })).toHaveAttribute('href', '/app/conta')
    expect(screen.getByRole('button', { name: 'Sair' })).toBeInTheDocument()
    const escuro = screen.getByRole('switch', { name: 'Modo escuro' })
    expect(escuro).toBeChecked()
    fireEvent.click(escuro)
    expect(onToggleTheme).toHaveBeenCalledTimes(1)
  })

  it('Escape fecha o menu do usuario', () => {
    montar()
    abrirMenu()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('link', { name: 'Minha conta' })).toBeNull()
  })
})
