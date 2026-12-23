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
    const art = within(screen.getByRole('article'))
    const ver = art.getByRole('link', { name: 'Visualizar' })
    expect(ver).toHaveAttribute('href', 'https://x/a.pdf')
    expect(ver).toHaveAttribute('target', '_blank')
    expect(ver).toHaveAttribute('rel', 'noopener noreferrer')
    expect(art.getByRole('link', { name: 'Baixar' })).toHaveAttribute('href', 'https://x/a.pdf?baixar=1')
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

  it('cabecalho com o logo e o titulo', async () => {
    abrir('/consulta')
    expect(screen.getByRole('img', { name: 'Health & Safety' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Certificados dos seus aparelhos' })).toBeInTheDocument()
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

describe('ConsultaPage - frota grande', () => {
  function frota(n: number, over: (i: number) => Record<string, unknown> = () => ({})) {
    return Array.from({ length: n }, (_, i) => aparelho({ id: i + 1, serie: `SER-${i + 1}`, ...over(i) }))
  }
  function respondeCnpj(aparelhos: unknown[], resumo = { em_dia: aparelhos.length, vencendo: 0, vencido: 0, sem_data: 0 }) {
    respostas['/cnpj/'] = () => resp({ nome: 'ACME', cnpj: '12345678000181', resumo, aparelhos })
  }
  beforeEach(() => { window.scrollTo = vi.fn() as unknown as typeof window.scrollTo })

  it('pagina de 9 em 9 com numeros de pagina', async () => {
    respondeCnpj(frota(12))
    abrir('/consulta/cnpj/12345678000181')
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(9))
    expect(screen.getByText('1–9 de 12')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Página anterior' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Página 1' })).toHaveAttribute('aria-current', 'page')
    await userEvent.click(screen.getByRole('button', { name: 'Página 2' }))
    expect(screen.getAllByRole('article')).toHaveLength(3)
    expect(screen.getByText('10–12 de 12')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Próxima página' })).toBeDisabled()
  })

  it('muda quantos aparelhos por pagina', async () => {
    respondeCnpj(frota(20))
    abrir('/consulta/cnpj/12345678000181')
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(9))
    await userEvent.click(screen.getByRole('button', { name: 'Página 2' }))
    await userEvent.selectOptions(screen.getByLabelText('Aparelhos por página'), '18')
    expect(screen.getAllByRole('article')).toHaveLength(18)
    expect(screen.getByText('1–18 de 20')).toBeInTheDocument()
  })

  it('sem paginacao quando cabe numa pagina', async () => {
    respondeCnpj(frota(3))
    abrir('/consulta/cnpj/12345678000181')
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(3))
    expect(screen.queryByRole('button', { name: 'Próxima página' })).toBeNull()
  })

  it('vencidos aparecem primeiro', async () => {
    respondeCnpj(frota(3, (i) => (i === 2 ? { status: 'vencido' } : {})),
      { em_dia: 2, vencendo: 0, vencido: 1, sem_data: 0 })
    abrir('/consulta/cnpj/12345678000181')
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(3))
    expect(within(screen.getAllByRole('article')[0]).getByText(/SER-3/)).toBeInTheDocument()
  })

  it('clicar no status filtra, volta a pagina 1, e clicar de novo desfaz', async () => {
    respondeCnpj(frota(15, (i) => (i < 2 ? { status: 'vencido' } : {})),
      { em_dia: 13, vencendo: 0, vencido: 2, sem_data: 0 })
    abrir('/consulta/cnpj/12345678000181')
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(9))
    await userEvent.click(screen.getByRole('button', { name: 'Próxima página' }))
    const vencido = screen.getByRole('button', { name: /Vencido: 2/ })
    await userEvent.click(vencido)
    expect(vencido).toHaveAttribute('aria-pressed', 'true')
    expect(vencido).toHaveClass('ring-danger')
    expect(screen.getAllByRole('article')).toHaveLength(2)
    expect(screen.getByText(/Mostrando só/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'ver todos' }))
    expect(vencido).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getAllByRole('article')).toHaveLength(9)
  })

  it('filtra por serie ou patrimonio', async () => {
    respondeCnpj(frota(12, (i) => (i === 7 ? { patrimonio: 'PAT-77' } : {})))
    abrir('/consulta/cnpj/12345678000181')
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(9))
    await userEvent.type(screen.getByLabelText('Filtrar por série ou patrimônio'), 'pat-77')
    expect(screen.getAllByRole('article')).toHaveLength(1)
    await userEvent.clear(screen.getByLabelText('Filtrar por série ou patrimônio'))
    await userEvent.type(screen.getByLabelText('Filtrar por série ou patrimônio'), 'nada')
    expect(screen.getByText('Nenhum aparelho com esse filtro.')).toBeInTheDocument()
  })

  it('certificados antigos ficam em Ver anteriores', async () => {
    respostas['/serie/'] = () => resp({ aparelhos: [aparelho({ certificados: [
      { tipo: 'calibracao', data: '2026-07-20', numero: 'V-3', url: 'https://x/3.pdf' },
      { tipo: 'calibracao', data: '2025-07-20', numero: 'V-2', url: 'https://x/2.pdf' },
      { tipo: 'calibracao', data: '2024-07-20', numero: 'V-1', url: 'https://x/1.pdf' },
    ] })] })
    abrir('/consulta/serie/S1')
    await waitFor(() => expect(screen.getByText(/Nº V-3/)).toBeInTheDocument())
    expect(screen.queryByText(/Nº V-2/)).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Ver anteriores (2)' }))
    expect(screen.getByText(/Nº V-2/)).toBeInTheDocument()
    expect(screen.getByText(/Nº V-1/)).toBeInTheDocument()
  })
})

describe('ConsultaPage - visualizar e baixar', () => {
  function cert(url: string) {
    return [{ tipo: 'calibracao', data: '2026-07-20', numero: 'V-1', url }]
  }

  it('olho abre a modal com o PDF no computador', async () => {
    respostas['/serie/'] = () => resp({ aparelhos: [aparelho({ certificados: cert('https://x/c.pdf?t=abc') })] })
    abrir('/consulta/serie/S1')
    const ver = within(await screen.findByRole('article')).getByRole('link', { name: 'Visualizar' })
    await userEvent.click(ver)
    const modal = screen.getByRole('dialog')
    expect(within(modal).getByTitle(/Certificado/)).toHaveAttribute('src', 'https://x/c.pdf?t=abc')
    expect(within(modal).getByRole('link', { name: 'Baixar' })).toHaveAttribute('href', 'https://x/c.pdf?t=abc&baixar=1')
    await userEvent.click(within(modal).getByRole('button', { name: /fechar/i }))
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('no celular o olho segue o link para uma aba nova, sem modal', async () => {
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: !q.includes('min-width'), media: q, addEventListener() {}, removeEventListener() {} }))
    respostas['/serie/'] = () => resp({ aparelhos: [aparelho({ certificados: cert('https://x/c.pdf?t=abc') })] })
    abrir('/consulta/serie/S1')
    const ver = within(await screen.findByRole('article')).getByRole('link', { name: 'Visualizar' })
    await userEvent.click(ver)
    expect(screen.queryByRole('dialog')).toBeNull()
    vi.unstubAllGlobals()
  })

  it('certificados gerais tambem tem visualizar e baixar', async () => {
    abrir('/consulta')
    await screen.findByText('Rastreabilidade RBC')
    const rodape = screen.getByRole('contentinfo')
    expect(within(rodape).getByRole('link', { name: 'Visualizar' })).toHaveAttribute('href', 'https://x/g.pdf')
    expect(within(rodape).getByRole('link', { name: 'Baixar' })).toHaveAttribute('href', 'https://x/g.pdf?baixar=1')
  })

  it('cartao sem certificado mostra o aviso no mesmo lugar', async () => {
    respostas['/serie/'] = () => resp({ aparelhos: [aparelho({ certificados: [] })] })
    abrir('/consulta/serie/S1')
    expect(await screen.findByText('Nenhum certificado disponível.')).toBeInTheDocument()
  })

  it('nome comprido do aparelho fica inteiro no title', async () => {
    const nome = 'Etilômetro Passivo de Bancada com Impressora Térmica Integrada'
    respostas['/serie/'] = () => resp({ aparelhos: [aparelho({ descricao: nome })] })
    abrir('/consulta/serie/S1')
    expect(await screen.findByRole('heading', { name: nome })).toHaveAttribute('title', nome)
  })
})

describe('ConsultaPage - nome do modulo do Phoebus', () => {
  it('mostra o nome curto no cartao', async () => {
    respostas['/serie/'] = () => resp({ aparelhos: [aparelho({ descricao: 'Módulo de Calibração do Bafômetro Automatizado PHOEBUS' })] })
    abrir('/consulta/serie/S1')
    expect(await screen.findByRole('heading', { name: 'Módulo de Calibração Phoebus' })).toBeInTheDocument()
  })
})
