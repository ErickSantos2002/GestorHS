import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'

let mockUser: { funcao: string } = { funcao: 'Financeiro' }
vi.mock('../../auth/AuthContext', () => ({ useAuth: () => ({ user: mockUser }) }))

const { proposta, trocarProposta } = vi.hoisted(() => ({ proposta: vi.fn(), trocarProposta: vi.fn() }))
vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>()
  return { ...real, caixasApi: { ...real.caixasApi, proposta, trocarProposta } }
})

const { faturar, desfaturar, baixarPdf } = vi.hoisted(() => ({
  faturar: vi.fn(), desfaturar: vi.fn(), baixarPdf: vi.fn(),
}))
vi.mock('../propostas/api', async (orig) => {
  const real = await orig<typeof import('../propostas/api')>()
  return { ...real, propostasApi: { ...real.propostasApi, faturar, desfaturar, baixarPdf } }
})

import { ApiError } from '../../lib/api'
import { PropostaCaixaCard } from './PropostaCaixaCard'

const PROPOSTA = {
  id: 42,
  numero: 189,
  data: '2026-08-20',
  cliente_nome: 'CONCREFER INDUSTRIA E COMERCIO',
  cliente_documento: '01899414000167',
  total: 790,
  faturada: false,
  faturada_em: null as string | null,
  faturada_por: null as string | null,
  is_deleted: false,
  deleted_at: null as string | null,
}

describe('PropostaCaixaCard', () => {
  beforeEach(() => {
    mockUser = { funcao: 'Financeiro' }
    vi.clearAllMocks()
    proposta.mockResolvedValue({ ...PROPOSTA })
  })

  it('mostra numero, data, cliente, CNPJ e valor', async () => {
    render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)

    expect(await screen.findByText('Proposta #189')).toBeTruthy()
    expect(screen.getByText('20/08/2026')).toBeTruthy()
    expect(screen.getByText('CONCREFER INDUSTRIA E COMERCIO')).toBeTruthy()
    expect(screen.getByText('01.899.414/0001-67')).toBeTruthy()
    expect(screen.getByText('R$ 790,00')).toBeTruthy()
  })

  it('nao busca nem desenha nada quando a caixa nao tem numero de proposta', () => {
    const { container } = render(<PropostaCaixaCard caixaId={952} numeroProposta={null} />)
    expect(proposta).not.toHaveBeenCalled()
    expect(container.firstChild).toBeNull()
  })

  it('nao desenha nada quando o numero e do CRM antigo (404)', async () => {
    proposta.mockRejectedValue(new ApiError(404, 'proposta não encontrada'))
    const { container } = render(<PropostaCaixaCard caixaId={952} numeroProposta={16511} />)

    await waitFor(() => expect(proposta).toHaveBeenCalled())
    await waitFor(() => expect(container.firstChild).toBeNull())
  })

  it('marca como faturada e passa a mostrar quem faturou', async () => {
    faturar.mockResolvedValue({ ...PROPOSTA, faturada: true, faturada_em: '2026-08-27T12:00:00Z', faturada_por: 'Fulano' })
    render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)

    fireEvent.click(await screen.findByText('Marcar como faturada'))

    await waitFor(() => expect(faturar).toHaveBeenCalledWith(42))
    expect(await screen.findByText('Faturada')).toBeTruthy()
    expect(screen.getByText(/Fulano/)).toBeTruthy()
    expect(screen.queryByText('Marcar como faturada')).toBeNull()
  })

  it('esconde o botao de faturar de quem nao e Financeiro nem Admin', async () => {
    mockUser = { funcao: 'Laboratório' }
    render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)

    await screen.findByText('Proposta #189')
    expect(screen.queryByText('Marcar como faturada')).toBeNull()
  })

  it('Financeiro e Admin veem o desfazer de uma proposta ja faturada; Laboratorio nao', async () => {
    // Desfazer era exclusivo do Admin ate 04/09/2026: quem marca o faturamento e'
    // quem descobre o engano, entao desfaz tambem.
    proposta.mockResolvedValue({ ...PROPOSTA, faturada: true, faturada_em: '2026-08-27T12:00:00Z', faturada_por: 'Fulano' })

    // cada render tem o seu container: nao dependo de os renders anteriores
    // continuarem no document.
    async function veODesfazer(funcao: string) {
      mockUser = { funcao }
      const { container } = render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)
      await within(container).findByText('Faturada')
      return within(container).queryByText('Desfazer faturamento') !== null
    }

    expect(await veODesfazer('Financeiro')).toBe(true)
    expect(await veODesfazer('Administrador')).toBe(true)
    expect(await veODesfazer('Laboratório')).toBe(false)
  })

  it('proposta desabilitada aparece marcada e sem o faturar', async () => {
    proposta.mockResolvedValue({ ...PROPOSTA, is_deleted: true, deleted_at: '2026-08-05T10:00:00Z' })
    render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)

    expect(await screen.findByText('Desabilitada')).toBeTruthy()
    expect(screen.queryByText('Marcar como faturada')).toBeNull()
    // Conferir o documento continua valendo — e' o que o Financeiro precisa ver.
    expect(screen.getByText('Visualizar')).toBeTruthy()
    expect(screen.getByText('Baixar')).toBeTruthy()
  })

  it('baixa o PDF pelo numero da proposta', async () => {
    baixarPdf.mockResolvedValue(new Blob([new Uint8Array([1])], { type: 'application/pdf' }))
    render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)

    fireEvent.click(await screen.findByText('Baixar'))
    await waitFor(() => expect(baixarPdf).toHaveBeenCalledWith(42))
  })

  it('abre a modal de visualizacao, que busca o PDF da proposta', async () => {
    baixarPdf.mockResolvedValue(new Blob([new Uint8Array([1])], { type: 'application/pdf' }))
    render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)

    fireEvent.click(await screen.findByText('Visualizar'))

    // A modal reusada de propostas busca o PDF ao montar — e a prova de que abriu.
    await waitFor(() => expect(baixarPdf).toHaveBeenCalledWith(42))
    expect(screen.getAllByText('Proposta #189').length).toBe(2)  // card + titulo da modal
  })

  describe('Faturar em outro CNPJ', () => {
    const FAT = {
      destinatario: { tipo: 'cliente', id: 1, nome: 'FILIAL OBRA LTDA', documento: '12345678000195' },
      faturamento: { tipo: 'empresa', id: 7, nome: 'MATRIZ SA', documento: '01899414000167', inscricao_estadual: '123456' },
    }

    it('mostra bloco de faturamento em outro CNPJ', async () => {
      proposta.mockResolvedValue({ ...PROPOSTA, ...FAT })
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)

      expect(await screen.findByText('Faturar em outro CNPJ:')).toBeTruthy()
      expect(screen.getByText(/MATRIZ SA — CNPJ 01\.899\.414\/0001-67 · IE 123456/)).toBeTruthy()
      expect(screen.getByText(/Equipamentos de FILIAL OBRA LTDA — CNPJ 12\.345\.678\/0001-95/)).toBeTruthy()
    })

    it('rotula CPF com 11 digitos', async () => {
      proposta.mockResolvedValue({
        ...PROPOSTA, ...FAT,
        faturamento: { ...FAT.faturamento, documento: '52998224725' },
      })
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)
      expect(await screen.findByText(/MATRIZ SA — CPF 529\.982\.247-25/)).toBeTruthy()
    })

    it('documento fora do padrao aparece sem rotulo', async () => {
      proposta.mockResolvedValue({
        ...PROPOSTA, ...FAT,
        faturamento: { ...FAT.faturamento, documento: '123456' },
      })
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)
      const el = await screen.findByText(/MATRIZ SA — 123456/)
      expect(el.textContent).not.toMatch(/CNPJ 123456|CPF 123456/)
    })

    it('sem faturamento nao mostra bloco', async () => {
      proposta.mockResolvedValue({ ...PROPOSTA, faturamento: null })
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)
      await screen.findByText('Proposta #189')
      expect(screen.queryByText('Faturar em outro CNPJ:')).toBeNull()
    })

    it('faturar com faturamento pede confirmacao e so chama api ao confirmar', async () => {
      proposta.mockResolvedValue({ ...PROPOSTA, ...FAT })
      faturar.mockResolvedValue({ ...PROPOSTA, ...FAT, faturada: true, faturada_por: 'Fulano' })
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)

      fireEvent.click(await screen.findByText('Marcar como faturada'))
      expect(screen.getByText(/A nota foi emitida em MATRIZ SA — CNPJ 01\.899\.414\/0001-67\?/)).toBeTruthy()
      expect(faturar).not.toHaveBeenCalled()

      fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }))
      expect(faturar).not.toHaveBeenCalled()
      expect(screen.queryByRole('button', { name: 'Confirmar' })).toBeNull()

      fireEvent.click(screen.getByText('Marcar como faturada'))
      fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }))
      await waitFor(() => expect(faturar).toHaveBeenCalledWith(42))
    })

    it('faturar sem faturamento chama api direto', async () => {
      faturar.mockResolvedValue({ ...PROPOSTA, faturada: true, faturada_por: 'Fulano' })
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} />)
      fireEvent.click(await screen.findByText('Marcar como faturada'))
      await waitFor(() => expect(faturar).toHaveBeenCalledWith(42))
      expect(screen.queryByRole('button', { name: 'Confirmar' })).toBeNull()
    })
  })

  describe('Trocar proposta', () => {
    it('Comercial Pos-Vendas ve o botao ate a fase 7', async () => {
      mockUser = { funcao: 'Comercial Pós-Vendas' }
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} fase={7} onTrocada={vi.fn()} />)
      expect(await screen.findByRole('button', { name: 'Trocar proposta' })).toBeTruthy()
    })

    it('some na caixa finalizada', async () => {
      mockUser = { funcao: 'Administrador' }
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} fase={8} onTrocada={vi.fn()} />)
      await screen.findByText('Proposta #189')
      expect(screen.queryByRole('button', { name: 'Trocar proposta' })).toBeNull()
    })

    it('Financeiro nao ve o botao', async () => {
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} fase={10} onTrocada={vi.fn()} />)
      await screen.findByText('Proposta #189')
      expect(screen.queryByRole('button', { name: 'Trocar proposta' })).toBeNull()
    })

    it('envia o numero novo e avisa a pagina', async () => {
      mockUser = { funcao: 'Comercial Pós-Vendas' }
      trocarProposta.mockResolvedValue({})
      const onTrocada = vi.fn()
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} fase={10} onTrocada={onTrocada} />)
      fireEvent.click(await screen.findByRole('button', { name: 'Trocar proposta' }))
      fireEvent.change(screen.getByLabelText('Número da proposta correta'), { target: { value: '191' } })
      fireEvent.click(screen.getByRole('button', { name: 'Trocar' }))
      await waitFor(() => expect(onTrocada).toHaveBeenCalled())
      expect(trocarProposta).toHaveBeenCalledWith(952, 191)
    })

    it('mostra a recusa do servidor', async () => {
      mockUser = { funcao: 'Comercial Pós-Vendas' }
      trocarProposta.mockRejectedValue(new ApiError(422, 'proposta 191 e\' do cliente 5'))
      render(<PropostaCaixaCard caixaId={952} numeroProposta={189} fase={10} onTrocada={vi.fn()} />)
      fireEvent.click(await screen.findByRole('button', { name: 'Trocar proposta' }))
      fireEvent.change(screen.getByLabelText('Número da proposta correta'), { target: { value: '191' } })
      fireEvent.click(screen.getByRole('button', { name: 'Trocar' }))
      expect(await screen.findByText("proposta 191 e' do cliente 5")).toBeTruthy()
    })
  })
})
