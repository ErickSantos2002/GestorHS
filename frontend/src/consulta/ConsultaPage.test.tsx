import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Routes, Route, useNavigate } from 'react-router-dom'
import ConsultaRoutes from './routes'
import { mascararCnpj } from './api'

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
    expect(within(art).getByText('Para receber este certificado, fale com o Suporte.')).toBeInTheDocument()
  })

  it('rodape lista os gerais antes de qualquer busca', async () => {
    abrir('/consulta')
    await waitFor(() => expect(screen.getByText('Rastreabilidade RBC')).toBeInTheDocument())
    expect(screen.getByText('Certificados da Health & Safety')).toBeInTheDocument()
  })
})

describe('mascararCnpj', () => {
  it.each([
    ['1', '1'], ['12', '12'], ['123', '12.3'], ['1234', '12.34'], ['12345', '12.345'],
    ['123456', '12.345.6'], ['1234567', '12.345.67'], ['12345678', '12.345.678'],
    ['123456789', '12.345.678/9'], ['1234567800', '12.345.678/00'], ['12345678000', '12.345.678/000'],
    ['123456780001', '12.345.678/0001'], ['1234567800018', '12.345.678/0001-8'],
    ['12345678000181', '12.345.678/0001-81'], ['123456780001819999', '12.345.678/0001-81'],
  ])('%s -> %s', (entrada, saida) => {
    expect(mascararCnpj(entrada)).toBe(saida)
    expect(mascararCnpj(saida)).toBe(saida)
  })
})

describe('ConsultaPage - fluxos', () => {
  it('digitar o CNPJ digito a digito termina com a mascara cheia e busca', async () => {
    respostas['/cnpj/'] = () => resp({
      nome: 'ACME', cnpj: '12345678000181',
      resumo: { em_dia: 1, vencendo: 0, vencido: 0, sem_data: 0 }, aparelhos: [aparelho()],
    })
    abrir('/consulta')
    const campo = screen.getByLabelText('CNPJ')
    await userEvent.type(campo, '12345678000181')
    expect(campo).toHaveValue('12.345.678/0001-81')
    await userEvent.click(screen.getByRole('button', { name: 'Consultar' }))
    await waitFor(() => expect(screen.getByText('ACME')).toBeInTheDocument())
    expect(fetchMock.mock.calls.some(([u]) => String(u).endsWith('/cnpj/12345678000181'))).toBe(true)
  })

  it('CNPJ vazio mostra mensagem local sem chamar a API', async () => {
    abrir('/consulta')
    await userEvent.click(screen.getByRole('button', { name: 'Consultar' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Informe o CNPJ.')
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes('/cnpj/'))).toBe(false)
  })

  it('reenviar a mesma consulta depois de 429 busca de novo', async () => {
    let n = 0
    respostas['/serie/'] = () => (++n === 1 ? resp({ detail: 'muitas consultas' }, 429) : resp({ aparelhos: [aparelho()] }))
    abrir('/consulta/serie/S1')
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('muitas consultas'))
    await userEvent.click(screen.getByRole('button', { name: 'Consultar' }))
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(1))
    expect(n).toBe(2)
  })

  it('voltar para /consulta limpa carregando e resultados', async () => {
    let solta: (r: Response) => void = () => {}
    respostas['/serie/'] = () => new Promise<Response>((r) => { solta = r })
    const { container } = render(
      <MemoryRouter initialEntries={['/consulta/serie/S1']}>
        <Routes><Route path="/consulta/*" element={<><ConsultaRoutes /><VoltarLink /></>} /></Routes>
      </MemoryRouter>,
    )
    expect(container.querySelector('.animate-spin, svg')).toBeTruthy()
    await userEvent.click(screen.getByText('vazio'))
    expect(screen.getByRole('button', { name: 'Consultar' })).not.toBeDisabled()
    solta(new Response(JSON.stringify({ aparelhos: [aparelho()] })))
    await new Promise((r) => setTimeout(r, 20))
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
  })
})

function VoltarLink() {
  const nav = useNavigate()
  return <button type="button" onClick={() => nav('/consulta')}>vazio</button>
}
