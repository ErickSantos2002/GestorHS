import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import ConsultaRoutes from './routes'

function resp(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status }))
}

function aparelho(over: Record<string, unknown> = {}) {
  return {
    id: 1, descricao: 'Mark X', serie: 'S1', patrimonio: null, ult_calibragem: '2026-07-20',
    prox_calibragem: '2027-07-20', status: 'em_dia',
    certificados: [{ tipo: 'calibracao', data: '2026-07-20', numero: 'V-1', url: 'https://x/a.pdf' }], ...over,
  }
}

let fetchMock: ReturnType<typeof vi.fn>
let gerais: unknown[]
let respostas: Record<string, () => Promise<Response>>

beforeEach(() => {
  gerais = [{ id: 9, nome: 'Rastreabilidade RBC', data: '2026-01-02', url: 'https://x/g.pdf' }]
  respostas = {}
  fetchMock = vi.fn((url: string) => {
    if (url.endsWith('/publico/consulta/gerais')) return resp(gerais)
    for (const [k, f] of Object.entries(respostas)) if (url.includes(k)) return f()
    return resp({ detail: 'x' }, 404)
  })
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => vi.unstubAllGlobals())

function abrir(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes><Route path="/consulta/*" element={<ConsultaRoutes />} /></Routes>
    </MemoryRouter>,
  )
}

describe('ConsultaPage', () => {
  it('link direto com CNPJ mascarado busca so com digitos', async () => {
    respostas['/cnpj/'] = () => resp({
      nome: 'ACME', cnpj: '12345678000190',
      resumo: { em_dia: 1, vencendo: 0, vencido: 0, sem_data: 0 }, aparelhos: [aparelho()],
    })
    abrir('/consulta/cnpj/12.345.678%2F0001-90')
    await waitFor(() => expect(screen.getByText('ACME')).toBeInTheDocument())
    expect(fetchMock.mock.calls.some(([u]) => String(u).endsWith('/publico/consulta/cnpj/12345678000190'))).toBe(true)
    const link = within(screen.getByRole('article')).getByRole('link', { name: 'Baixar PDF' })
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  })

  it('busca por serie mostra um cartao por aparelho sem nome do dono', async () => {
    respostas['/serie/'] = () => resp({ aparelhos: [aparelho(), aparelho({ id: 2, serie: 'S1' })] })
    abrir('/consulta')
    await userEvent.click(screen.getByRole('tab', { name: 'Série' }))
    await userEvent.type(screen.getByLabelText('Número de série'), 'S1')
    await userEvent.click(screen.getByRole('button', { name: 'Consultar' }))
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(2))
    expect(screen.queryByText(/ACME/)).not.toBeInTheDocument()
  })

  it.each([404, 422, 429])('mostra a mensagem do servidor no %i', async (status) => {
    respostas['/serie/'] = () => resp({ detail: `erro ${status} do servidor` }, status)
    abrir('/consulta/serie/S1')
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent(`erro ${status} do servidor`))
  })

  it('certificado sem url aparece sem botao', async () => {
    respostas['/serie/'] = () => resp({
      aparelhos: [aparelho({ certificados: [{ tipo: 'venda', data: '2026-03-01', numero: 'N9', url: null }] })],
    })
    abrir('/consulta/serie/S1')
    await waitFor(() => expect(screen.getByText('Venda')).toBeInTheDocument())
    expect(screen.getByText(/Nº N9/)).toBeInTheDocument()
    const art = screen.getByRole('article')
    expect(art.querySelector('a')).toBeNull()
  })

  it('rodape lista os gerais antes de qualquer busca', async () => {
    abrir('/consulta')
    await waitFor(() => expect(screen.getByText('Rastreabilidade RBC')).toBeInTheDocument())
    expect(screen.getByText('Certificados da Health & Safety')).toBeInTheDocument()
  })
})
