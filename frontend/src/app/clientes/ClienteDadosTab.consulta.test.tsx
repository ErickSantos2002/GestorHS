import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'

vi.mock('../../auth/AuthContext', () => ({ useAuth: () => ({ user: { funcao: 'Financeiro' } }) }))

const { clienteCtx } = vi.hoisted(() => ({
  clienteCtx: { cliente: { id: 5, nome: 'ACME', ativo: true, cgc: '12.345.678/0001-90' } as Record<string, unknown>, recarregar: () => {} },
}))
vi.mock('./ClienteLayout', () => ({ useCliente: () => clienteCtx }))

vi.mock('../cadastros/api', () => ({ gruposApi: { listar: () => Promise.resolve([]) } }))
vi.mock('./EmpresasVinculadasSection', () => ({ EmpresasVinculadasSection: () => <div>empresas</div> }))
vi.mock('./FuncionariosSection', () => ({ FuncionariosSection: () => <div>funcionarios</div> }))

import { ClienteDadosTab } from './ClienteDadosTab'

describe('ClienteDadosTab (link da consulta publica)', () => {
  beforeEach(() => {
    clienteCtx.cliente.cgc = '12.345.678/0001-90'
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: vi.fn().mockResolvedValue(undefined) }, configurable: true })
  })

  it('copia a URL com o CNPJ so em digitos e confirma', async () => {
    render(<ClienteDadosTab />)
    fireEvent.click(await screen.findByRole('button', { name: /link da consulta/i }))
    const url = `${window.location.origin}/consulta/cnpj/12345678000190`
    expect(navigator.clipboard.writeText).toHaveBeenCalledWith(url)
    expect(await screen.findByText(/link copiado/i)).toBeInTheDocument()
  })

  it('sem clipboard mostra a URL para copiar a mao', async () => {
    Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true })
    render(<ClienteDadosTab />)
    fireEvent.click(await screen.findByRole('button', { name: /link da consulta/i }))
    expect(await screen.findByDisplayValue(`${window.location.origin}/consulta/cnpj/12345678000190`)).toBeInTheDocument()
  })

  it('sem CNPJ o botao nao aparece', async () => {
    clienteCtx.cliente.cgc = ''
    render(<ClienteDadosTab />)
    await screen.findByText('empresas')
    expect(screen.queryByRole('button', { name: /link da consulta/i })).toBeNull()
  })

  it('com CPF (11 digitos) no documento o botao nao aparece', async () => {
    clienteCtx.cliente.cgc = '529.982.247-25'
    render(<ClienteDadosTab />)
    await screen.findByText('empresas')
    expect(screen.queryByRole('button', { name: /link da consulta/i })).toBeNull()
  })
})
