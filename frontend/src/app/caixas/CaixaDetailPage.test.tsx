import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'

let mockUser = { funcao: 'Administrador' }
vi.mock('../../auth/AuthContext', () => ({
  useAuth: () => ({ user: mockUser })
}))

const { obter, desvincularOrdem, avancar, removerNotaFiscalCaixa, baixarNotaFiscalCaixa, reabrir, separar, vincularOrdem } = vi.hoisted(() => ({
  obter: vi.fn(), desvincularOrdem: vi.fn(), avancar: vi.fn(),
  removerNotaFiscalCaixa: vi.fn(), baixarNotaFiscalCaixa: vi.fn(), reabrir: vi.fn(), separar: vi.fn(), vincularOrdem: vi.fn(),
}))
vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>()
  return { ...real, caixasApi: { ...real.caixasApi, obter, desvincularOrdem, avancar, removerNotaFiscalCaixa, baixarNotaFiscalCaixa, reabrir, separar, vincularOrdem } }
})

import { ApiError } from '../../lib/api'
import { CaixaDetailPage } from './CaixaDetailPage'

const CAIXA = {
  id: 3, data: '2026-07-16', obs: null, total_os: 2, clientes: ['ACME'],
  ordens: [
    { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 7, fase_descricao: 'Preparando Retorno', fase_cor: 'abc' },
    { id: 11, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S2', fase: 5, fase_descricao: 'Laboratório', fase_cor: 'def' },
  ],
  notas_fiscais: [],
}

function tela() {
  return render(
    <MemoryRouter initialEntries={['/app/caixas/3']}>
      <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
    </MemoryRouter>,
  )
}

describe('CaixaDetailPage', () => {
  beforeEach(() => {
    mockUser = { funcao: 'Administrador' }
    obter.mockReset(); desvincularOrdem.mockReset()
    obter.mockResolvedValue({ ...CAIXA }); desvincularOrdem.mockResolvedValue({})
  })

  it('removeu o botão "Vincular OS existente"', async () => {
    tela()
    await screen.findByText('Caixa #3')
    expect(screen.queryByText('Vincular OS existente')).toBeNull()
  })

  it('removeu o fechar OS em lote (a caixa avança como um todo)', async () => {
    tela()
    await screen.findByText('Caixa #3')
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
    expect(screen.queryByText(/Fechar OS selecionadas/)).toBeNull()
  })
})

describe('CaixaDetailPage — avançar/cancelar caixa e sem conserto', () => {
  beforeEach(() => {
    mockUser = { funcao: 'Administrador' }
    obter.mockReset(); desvincularOrdem.mockReset()
  })

  it('bloqueia avancar caixa com aparelho pendente no lab', async () => {
    obter.mockResolvedValue({
      id: 7, fase: 5, ordens: [
        { id: 1, desfecho_lab: 'concluido', fase: 5 },
        { id: 2, desfecho_lab: 'pendente', fase: 5 }],
      notas_fiscais: [],
    })
    render(<MemoryRouter initialEntries={['/app/caixas/7']}><Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes></MemoryRouter>)
    const btn = await screen.findByRole('button', { name: /avançar caixa/i })
    expect(btn).toBeDisabled()
  })
})

describe('CaixaDetailPage — gating por funcao (role-based)', () => {
  beforeEach(() => {
    mockUser = { funcao: 'Administrador' }
    obter.mockReset(); desvincularOrdem.mockReset()
  })

  it('Laboratorio ve botao Avançar em fase 5, Comercial não', async () => {
    // Caixa em fase 5 (Laboratório é responsável)
    obter.mockResolvedValue({
      id: 5, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'],
      fase: 5,
      ordens: [
        { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 5, fase_descricao: 'Laboratório', fase_cor: 'abc', desfecho_lab: 'concluido' },
      ],
      notas_fiscais: [],
    })

    // Teste 1: Laboratório pode ver e clicar em "Avançar caixa"
    mockUser = { funcao: 'Laboratório' }
    const { unmount: unmount1 } = render(
      <MemoryRouter initialEntries={['/app/caixas/5']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
    await screen.findByText('Caixa #5')
    expect(screen.queryByRole('button', { name: /avançar caixa/i })).not.toBeNull()
    unmount1()

    // Teste 2: Comercial Pós-Vendas NÃO pode ver "Avançar caixa" em fase 5
    mockUser = { funcao: 'Comercial Pós-Vendas' }
    obter.mockResolvedValue({
      id: 5, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'],
      fase: 5,
      ordens: [
        { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 5, fase_descricao: 'Laboratório', fase_cor: 'abc', desfecho_lab: 'concluido' },
      ],
      notas_fiscais: [],
    })
    render(
      <MemoryRouter initialEntries={['/app/caixas/5']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
    await screen.findByText('Caixa #5')
    expect(screen.queryByRole('button', { name: /avançar caixa/i })).toBeNull()
  })

  it('Comercial ve botao Avançar em fase 6, Laboratorio não', async () => {
    // Caixa em fase 6 (Comercial é responsável)
    obter.mockResolvedValue({
      id: 6, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'],
      fase: 6,
      ordens: [
        { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 6, fase_descricao: 'Pós-Vendas', fase_cor: 'abc' },
      ],
      notas_fiscais: [],
    })

    // Teste 1: Comercial pode ver "Avançar caixa" em fase 6
    mockUser = { funcao: 'Comercial Pós-Vendas' }
    const { unmount: unmount1 } = render(
      <MemoryRouter initialEntries={['/app/caixas/6']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
    await screen.findByText('Caixa #6')
    expect(screen.queryByRole('button', { name: /avançar caixa/i })).not.toBeNull()
    unmount1()

    // Teste 2: Laboratório NÃO pode ver "Avançar caixa" em fase 6
    mockUser = { funcao: 'Laboratório' }
    obter.mockResolvedValue({
      id: 6, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'],
      fase: 6,
      ordens: [
        { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 6, fase_descricao: 'Pós-Vendas', fase_cor: 'abc' },
      ],
      notas_fiscais: [],
    })
    render(
      <MemoryRouter initialEntries={['/app/caixas/6']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
    await screen.findByText('Caixa #6')
    expect(screen.queryByRole('button', { name: /avançar caixa/i })).toBeNull()
  })

  it('Expedicao ve botao Avançar em fase 4, Laboratorio não', async () => {
    // Caixa em fase 4 (Expedição é responsável)
    obter.mockResolvedValue({
      id: 4, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'],
      fase: 4,
      ordens: [
        { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 4, fase_descricao: 'Recebido', fase_cor: 'abc' },
      ],
      notas_fiscais: [],
    })

    // Teste 1: Expedição pode ver "Avançar caixa" em fase 4
    mockUser = { funcao: 'Expedição' }
    const { unmount: unmount1 } = render(
      <MemoryRouter initialEntries={['/app/caixas/4']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
    await screen.findByText('Caixa #4')
    expect(screen.queryByRole('button', { name: /avançar caixa/i })).not.toBeNull()
    unmount1()

    // Teste 2: Laboratório NÃO pode ver "Avançar caixa" em fase 4
    mockUser = { funcao: 'Laboratório' }
    obter.mockResolvedValue({
      id: 4, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'],
      fase: 4,
      ordens: [
        { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 4, fase_descricao: 'Recebido', fase_cor: 'abc' },
      ],
      notas_fiscais: [],
    })
    render(
      <MemoryRouter initialEntries={['/app/caixas/4']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
    await screen.findByText('Caixa #4')
    expect(screen.queryByRole('button', { name: /avançar caixa/i })).toBeNull()
  })

  it('Financeiro ve botao Avançar em fase 10, Laboratorio não', async () => {
    // Caixa em fase 10 (Financeiro é responsável)
    obter.mockResolvedValue({
      id: 10, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'],
      fase: 10,
      ordens: [
        { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 10, fase_descricao: 'Financeiro', fase_cor: 'abc' },
      ],
      notas_fiscais: [],
    })

    // Teste 1: Financeiro pode ver "Avançar caixa" em fase 10
    mockUser = { funcao: 'Financeiro' }
    const { unmount: unmount1 } = render(
      <MemoryRouter initialEntries={['/app/caixas/10']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
    await screen.findByText('Caixa #10')
    expect(screen.queryByRole('button', { name: /avançar caixa/i })).not.toBeNull()
    unmount1()

    // Teste 2: Laboratório NÃO pode ver "Avançar caixa" em fase 10
    mockUser = { funcao: 'Laboratório' }
    obter.mockResolvedValue({
      id: 10, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'],
      fase: 10,
      ordens: [
        { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 10, fase_descricao: 'Financeiro', fase_cor: 'abc' },
      ],
      notas_fiscais: [],
    })
    render(
      <MemoryRouter initialEntries={['/app/caixas/10']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
    await screen.findByText('Caixa #10')
    expect(screen.queryByRole('button', { name: /avançar caixa/i })).toBeNull()
  })

  it('Laboratorio ve botao "Sem conserto", Expedicao não', async () => {
    // Caixa em fase 5 com OS em desfecho_lab: 'pendente'
    obter.mockResolvedValue({
      id: 5, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'],
      fase: 5,
      ordens: [
        { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 5, fase_descricao: 'Laboratório', fase_cor: 'abc', desfecho_lab: 'pendente' },
      ],
      notas_fiscais: [],
    })

    // Teste 1: Laboratório pode ver botão "Sem conserto"
    mockUser = { funcao: 'Laboratório' }
    const { unmount: unmount1 } = render(
      <MemoryRouter initialEntries={['/app/caixas/5']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
    await screen.findByText('Caixa #5')
    expect(screen.queryByRole('button', { name: 'Sem conserto' })).not.toBeNull()
    unmount1()

    // Teste 2: Expedição NÃO pode ver botão "Sem conserto"
    mockUser = { funcao: 'Expedição' }
    obter.mockResolvedValue({
      id: 5, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'],
      fase: 5,
      ordens: [
        { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 5, fase_descricao: 'Laboratório', fase_cor: 'abc', desfecho_lab: 'pendente' },
      ],
      notas_fiscais: [],
    })
    render(
      <MemoryRouter initialEntries={['/app/caixas/5']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
    await screen.findByText('Caixa #5')
    expect(screen.queryByRole('button', { name: 'Sem conserto' })).toBeNull()
  })
})

describe('CaixaDetailPage — cliente principal ao avancar Recebido multi-cliente', () => {
  beforeEach(() => {
    mockUser = { funcao: 'Administrador' }
    obter.mockReset(); desvincularOrdem.mockReset(); avancar.mockReset()
  })

  it('pede cliente principal ao avancar caixa recebido multi-cliente', async () => {
    obter.mockResolvedValue({
      id: 7, fase: 4, ordens: [
        { id: 1, cliente: 10, cliente_nome: 'A', fase: 4, desfecho_lab: 'pendente' },
        { id: 2, cliente: 20, cliente_nome: 'B', fase: 4, desfecho_lab: 'pendente' }],
      notas_fiscais: [],
    })
    render(<MemoryRouter initialEntries={['/app/caixas/7']}><Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes></MemoryRouter>)
    const btn = await screen.findByRole('button', { name: /avançar caixa/i })
    fireEvent.click(btn)
    expect(await screen.findByText(/cliente principal/i)).toBeInTheDocument()
    expect(avancar).not.toHaveBeenCalled()
  })

  it('avanca direto (sem seletor) quando ha so 1 cliente na caixa recebido', async () => {
    obter.mockResolvedValue({
      id: 8, fase: 4, ordens: [
        { id: 1, cliente: 10, cliente_nome: 'A', fase: 4, desfecho_lab: 'pendente' },
        { id: 2, cliente: 10, cliente_nome: 'A', fase: 4, desfecho_lab: 'pendente' }],
      notas_fiscais: [],
    })
    avancar.mockResolvedValue({ id: 8, fase: 5, ordens: [] })
    render(<MemoryRouter initialEntries={['/app/caixas/8']}><Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes></MemoryRouter>)
    const btn = await screen.findByRole('button', { name: /avançar caixa/i })
    fireEvent.click(btn)
    expect(screen.queryByText(/cliente principal/i)).toBeNull()
    expect(avancar).toHaveBeenCalledWith(8, { obs: null, cod_retorno: null })
  })
})

// ── Dispensa da nota fiscal ao sair do Financeiro ───────────────────────────
// Caixas do modelo antigo nao tem nota para anexar; sem isso o Administrador
// ficava sem saida na fase Financeiro.

describe('CaixaDetailPage — avancar sem nota fiscal', () => {
  const CAIXA_FIN = {
    id: 10, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'], fase: 10,
    ordens: [
      { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 10, fase_descricao: 'Financeiro', fase_cor: 'abc' },
    ],
    notas_fiscais: [],
  }

  function telaFin() {
    return render(
      <MemoryRouter initialEntries={['/app/caixas/10']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
  }

  beforeEach(() => {
    vi.clearAllMocks()
    obter.mockResolvedValue(CAIXA_FIN)
  })

  it('admin que confirma reenvia o avanco com a dispensa', async () => {
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    avancar
      .mockRejectedValueOnce(new ApiError(409, 'anexe a nota fiscal da caixa antes de confirmar o pagamento'))
      .mockResolvedValueOnce(CAIXA_FIN)
    mockUser = { funcao: 'Administrador' }
    telaFin()
    await screen.findByText('Caixa #10')

    fireEvent.click(screen.getByRole('button', { name: /avançar caixa/i }))
    await waitFor(() => expect(avancar).toHaveBeenCalledTimes(2))
    expect(avancar.mock.calls[0][1].sem_nota_fiscal).toBeUndefined()
    expect(avancar.mock.calls[1][1].sem_nota_fiscal).toBe(true)
    confirmar.mockRestore()
  })

  it('admin que recusa nao avanca e ve o erro', async () => {
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(false)
    avancar.mockRejectedValue(new ApiError(409, 'anexe a nota fiscal da caixa antes de confirmar o pagamento'))
    mockUser = { funcao: 'Administrador' }
    telaFin()
    await screen.findByText('Caixa #10')

    fireEvent.click(screen.getByRole('button', { name: /avançar caixa/i }))
    await screen.findByText(/anexe a nota fiscal/i)
    expect(avancar).toHaveBeenCalledTimes(1)
    confirmar.mockRestore()
  })

  it('Financeiro nem chega a ser perguntado — so ve o erro', async () => {
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    avancar.mockRejectedValue(new ApiError(409, 'anexe a nota fiscal da caixa antes de confirmar o pagamento'))
    mockUser = { funcao: 'Financeiro' }
    telaFin()
    await screen.findByText('Caixa #10')

    fireEvent.click(screen.getByRole('button', { name: /avançar caixa/i }))
    await screen.findByText(/anexe a nota fiscal/i)
    expect(confirmar).not.toHaveBeenCalled()
    expect(avancar).toHaveBeenCalledTimes(1)
    confirmar.mockRestore()
  })
})

// ── Seção de notas fiscais na tela da caixa ─────────────────────────────────
// Listar, baixar e remover. A janela de correção (anexar/remover) vai do
// Financeiro (10) até Preparando Retorno (7) — por POSIÇÃO, não por ID cru.

describe('CaixaDetailPage — seção de notas fiscais', () => {
  const CAIXA_NOTAS = {
    id: 1, data: '2026-07-16', obs: null, total_os: 1, clientes: ['ACME'], fase: 10,
    ordens: [
      { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 10, fase_descricao: 'Financeiro', fase_cor: 'abc' },
    ],
    notas_fiscais: [
      { id: 111, numero: '111', criado_em: '2026-09-01T10:00:00' },
      { id: 222, numero: '222', criado_em: '2026-09-02T10:00:00' },
    ],
  }

  function telaNotas() {
    return render(
      <MemoryRouter initialEntries={['/app/caixas/1']}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
  }

  beforeEach(() => {
    mockUser = { funcao: 'Administrador' }
    vi.clearAllMocks()
  })

  it('lista as notas fiscais da caixa', async () => {
    // caixa em fase 10 com duas notas
    obter.mockResolvedValue(CAIXA_NOTAS)
    telaNotas()
    expect(await screen.findByText('NF 111')).toBeInTheDocument()
    expect(screen.getByText('NF 222')).toBeInTheDocument()
  })

  it('remover chama a API e recarrega', async () => {
    obter.mockResolvedValue(CAIXA_NOTAS)
    removerNotaFiscalCaixa.mockResolvedValue({ ...CAIXA_NOTAS, notas_fiscais: [CAIXA_NOTAS.notas_fiscais[1]] })
    telaNotas()
    await screen.findByText('NF 111')

    fireEvent.click(screen.getByRole('button', { name: /remover nota 111/i }))
    // Nome exato: a caixa em fase 10 tambem tem "Avançar caixa — Confirmar
    // pagamento", que bateria com /confirmar/i.
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }))
    await waitFor(() => expect(removerNotaFiscalCaixa).toHaveBeenCalledWith(1, 111))
  })

  it('o botao de anexar aparece em preparando retorno', async () => {
    // caixa em fase 7: a janela de correcao vai ate aqui
    obter.mockResolvedValue({ ...CAIXA_NOTAS, fase: 7 })
    telaNotas()
    expect(await screen.findByRole('button', { name: /anexar nota fiscal/i })).toBeInTheDocument()
  })

  it('o botao de anexar some em finalizada', async () => {
    // caixa em fase 8
    obter.mockResolvedValue({ ...CAIXA_NOTAS, fase: 8 })
    telaNotas()
    await screen.findByText(/ordens de serviço/i)
    expect(screen.queryByRole('button', { name: /anexar nota fiscal/i })).not.toBeInTheDocument()
  })

  it('usuario sem permissao (Laboratorio) nao ve anexar nem remover, mesmo dentro da janela', async () => {
    // caixa em fase 10 (dentro da janela) — a condicao e' naJanelaDaNota && podeAnexarNF,
    // e so o primeiro fator era exercitado ate aqui.
    mockUser = { funcao: 'Laboratório' }
    obter.mockResolvedValue(CAIXA_NOTAS)
    telaNotas()
    await screen.findByText('NF 111')
    expect(screen.queryByRole('button', { name: /anexar nota fiscal/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /remover nota/i })).not.toBeInTheDocument()
  })
})

describe('CaixaDetailPage — OS cancelada sai da lista', () => {
  const CAIXA_COM_CANCELADA = {
    id: 3, data: '2026-09-09', obs: null, fase: 5, total_os: 2, clientes: ['ACME'],
    ordens: [
      { id: 10, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S1', fase: 5, fase_descricao: 'Laboratório', fase_cor: 'abc', desfecho_lab: 'concluido' },
      { id: 11, cliente: 1, cliente_nome: 'ACME', equipamento_descricao: 'Bafômetro', equipamento_serie: 'S2', fase: 9, fase_descricao: 'Cancelada', fase_cor: 'def', desfecho_lab: 'pendente' },
    ],
    notas_fiscais: [],
  }

  beforeEach(() => {
    mockUser = { funcao: 'Administrador' }
    vi.clearAllMocks()
    obter.mockResolvedValue(CAIXA_COM_CANCELADA)
  })

  it('conta e lista so as OS ativas', async () => {
    tela()
    expect(await screen.findByText('Ordens de serviço (1)')).toBeInTheDocument()
    // A cancelada nao esta na TABELA (o jsdom nao esconde o conteudo de um
    // <details> fechado, entao a busca precisa ser dentro da tabela).
    const tabela = within(screen.getByRole('table'))
    expect(tabela.getByRole('link', { name: '#10' })).toBeInTheDocument()
    expect(tabela.queryByRole('link', { name: '#11' })).toBeNull()
  })

  it('mostra as canceladas num bloco dobrado, fora da tabela', async () => {
    const { container } = tela()
    expect(await screen.findByText('1 OS cancelada')).toBeInTheDocument()
    const bloco = container.querySelector('details')
    expect(bloco).not.toBeNull()
    expect(within(bloco as HTMLElement).getByRole('link', { name: '#11' })).toBeInTheDocument()
  })

  it('nao mostra o bloco quando nao ha cancelada', async () => {
    obter.mockResolvedValue({ ...CAIXA_COM_CANCELADA, ordens: [CAIXA_COM_CANCELADA.ordens[0]] })
    tela()
    await screen.findByText('Ordens de serviço (1)')
    expect(screen.queryByText(/OS cancelada/)).toBeNull()
  })
})

describe('CaixaDetailPage — reabrir como nova caixa', () => {
  const CANCELADA = { id: 337, fase: null, data: '2026-04-06', total_os: 1, clientes: ['INPASA'],
    ordens: [{ id: 9927, cliente: 1, cliente_nome: 'INPASA', fase: 9, desfecho_lab: 'concluido' }],
    notas_fiscais: [] }

  function telaCaixa(id: number) {
    return render(
      <MemoryRouter initialEntries={[`/app/caixas/${id}`]}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
  }

  beforeEach(() => {
    mockUser = { funcao: 'Administrador' }
    obter.mockReset(); reabrir.mockReset()
  })

  it('caixa cancelada mostra o botao e, ao confirmar, abre a caixa nova', async () => {
    obter.mockImplementation((id: number) => Promise.resolve(
      id === 337 ? { ...CANCELADA } : { ...CANCELADA, id: 1200, fase: 4, ordens: [] }))
    reabrir.mockResolvedValue({ ...CANCELADA, id: 1200, fase: 4 })
    telaCaixa(337)
    fireEvent.click(await screen.findByRole('button', { name: /reabrir como nova caixa/i }))
    fireEvent.click(screen.getByRole('button', { name: /criar caixa nova/i }))
    await screen.findByText('Caixa #1200')
    expect(reabrir).toHaveBeenCalledWith(337)
  })

  it('caixa em andamento nao mostra o botao', async () => {
    obter.mockResolvedValue({ ...CANCELADA, fase: 6, ordens: [{ ...CANCELADA.ordens[0], fase: 6 }] })
    telaCaixa(337)
    await screen.findByText('Caixa #337')
    expect(screen.queryByRole('button', { name: /reabrir como nova caixa/i })).toBeNull()
  })

  it('quem nao abre OS nao ve o botao', async () => {
    mockUser = { funcao: 'Laboratório' }
    obter.mockResolvedValue({ ...CANCELADA })
    telaCaixa(337)
    await screen.findByText('Caixa #337')
    expect(screen.queryByRole('button', { name: /reabrir como nova caixa/i })).toBeNull()
  })

  it('mostra o erro do servidor (aparelho com OS ativa)', async () => {
    obter.mockResolvedValue({ ...CANCELADA })
    reabrir.mockRejectedValue(new ApiError(409, 'aparelho já possui OS ativa: #1 (caixa #2)'))
    telaCaixa(337)
    fireEvent.click(await screen.findByRole('button', { name: /reabrir como nova caixa/i }))
    fireEvent.click(screen.getByRole('button', { name: /criar caixa nova/i }))
    expect(await screen.findByText(/aparelho já possui OS ativa/)).toBeTruthy()
  })
})

describe('CaixaDetailPage — separar em caixa nova', () => {
  const os_ = (id: number, cliente_nome: string, fase = 6) => ({
    id, cliente: id, cliente_nome, equipamento_descricao: 'Mercury', equipamento_serie: `S${id}`,
    fase, fase_descricao: 'Pós-Vendas', fase_cor: 'abc', desfecho_lab: 'concluido',
  })
  const CX = { id: 1285, fase: 6, data: '2026-11-19', obs: 'Paranagua', total_os: 3, clientes: [],
    ordens: [os_(11829, 'Paranagua II'), os_(11830, 'Sao Franc do Sul'), os_(11831, 'Velha', 9)],
    notas_fiscais: [] }

  function telaCaixa(id = 1285) {
    return render(
      <MemoryRouter initialEntries={[`/app/caixas/${id}`]}>
        <Routes><Route path="/app/caixas/:id" element={<CaixaDetailPage />} /></Routes>
      </MemoryRouter>,
    )
  }

  beforeEach(() => {
    mockUser = { funcao: 'Expedição' }
    obter.mockReset(); separar.mockReset()
    obter.mockImplementation((id: number) => Promise.resolve(
      id === 1285 ? { ...CX } : { ...CX, id, ordens: [os_(11830, 'Sao Franc do Sul')] }))
  })

  it('mostra checkbox so nas OS ativas e o botao so com alguma marcada', async () => {
    telaCaixa()
    await screen.findByText('Caixa #1285')
    expect(screen.getByRole('checkbox', { name: 'Selecionar OS #11829' })).toBeTruthy()
    expect(screen.getByRole('checkbox', { name: 'Selecionar OS #11830' })).toBeTruthy()
    expect(screen.queryByRole('checkbox', { name: 'Selecionar OS #11831' })).toBeNull()
    expect(screen.queryByRole('button', { name: /separar em caixa nova/i })).toBeNull()
    fireEvent.click(screen.getByRole('checkbox', { name: 'Selecionar OS #11830' }))
    expect(screen.getByRole('button', { name: 'Separar em caixa nova (1)' })).toBeTruthy()
  })

  it('marcar todas as ativas desabilita o botao', async () => {
    telaCaixa()
    await screen.findByText('Caixa #1285')
    fireEvent.click(screen.getByRole('checkbox', { name: 'Selecionar OS #11829' }))
    fireEvent.click(screen.getByRole('checkbox', { name: 'Selecionar OS #11830' }))
    expect((screen.getByRole('button', { name: 'Separar em caixa nova (2)' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('confirma, chama a API e abre a caixa nova; avisa do CRM no Pos-Vendas', async () => {
    separar.mockResolvedValue({ ...CX, id: 1400 })
    telaCaixa()
    await screen.findByText('Caixa #1285')
    fireEvent.click(screen.getByRole('checkbox', { name: 'Selecionar OS #11830' }))
    fireEvent.click(screen.getByRole('button', { name: 'Separar em caixa nova (1)' }))
    const dialogo = await screen.findByTestId('modal-backdrop')
    expect(within(dialogo).getByText(/CRM/)).toBeTruthy()
    fireEvent.click(within(dialogo).getByRole('button', { name: /^separar$/i }))
    await screen.findByText('Caixa #1400')
    expect(separar).toHaveBeenCalledWith(1285, [11830])
  })

  it('mostra o erro do servidor no modal', async () => {
    separar.mockRejectedValue(new ApiError(409, 'a caixa original precisa ficar com pelo menos uma OS'))
    telaCaixa()
    await screen.findByText('Caixa #1285')
    fireEvent.click(screen.getByRole('checkbox', { name: 'Selecionar OS #11830' }))
    fireEvent.click(screen.getByRole('button', { name: 'Separar em caixa nova (1)' }))
    const dialogo = await screen.findByTestId('modal-backdrop')
    fireEvent.click(within(dialogo).getByRole('button', { name: /^separar$/i }))
    await waitFor(() => expect(within(dialogo).getByText(/pelo menos uma OS/)).toBeTruthy())
  })

  it('OS marcada que saiu da caixa (Mover) nao vai junto no separar', async () => {
    const tres = { ...CX, ordens: [os_(11829, 'Paranagua II'), os_(11830, 'Sao Franc do Sul'), os_(11832, 'Outro')] }
    const sem30 = { ...tres, ordens: tres.ordens.filter((o) => o.id !== 11830) }
    obter.mockReset()
    obter.mockResolvedValueOnce(tres).mockResolvedValue(sem30)
    vincularOrdem.mockResolvedValue({})
    separar.mockResolvedValue({ ...CX, id: 1400 })
    telaCaixa()
    await screen.findByText('Caixa #1285')
    fireEvent.click(screen.getByRole('checkbox', { name: 'Selecionar OS #11830' }))
    // move a 11830 para outra caixa pelo "Mover"
    const linha = screen.getByRole('checkbox', { name: 'Selecionar OS #11830' }).closest('tr')!
    fireEvent.click(within(linha).getByRole('button', { name: 'Mover' }))
    fireEvent.change(screen.getByLabelText(/caixa destino/i), { target: { value: '7' } })
    fireEvent.click(within(screen.getByTestId('modal-backdrop')).getByRole('button', { name: /^mover$/i }))
    await waitFor(() => expect(screen.queryByRole('checkbox', { name: 'Selecionar OS #11830' })).toBeNull())
    fireEvent.click(screen.getByRole('checkbox', { name: 'Selecionar OS #11832' }))
    fireEvent.click(screen.getByRole('button', { name: 'Separar em caixa nova (1)' }))
    const dialogo = await screen.findByTestId('modal-backdrop')
    fireEvent.click(within(dialogo).getByRole('button', { name: /^separar$/i }))
    await waitFor(() => expect(separar).toHaveBeenCalled())
    expect(separar).toHaveBeenCalledWith(1285, [11832])
  })

  it('caixa no Financeiro nao tem checkbox', async () => {
    obter.mockResolvedValue({ ...CX, fase: 10, ordens: CX.ordens.map((o) => ({ ...o, fase: 10 })) })
    telaCaixa()
    await screen.findByText('Caixa #1285')
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
  })

  it('quem nao abre OS nao tem checkbox', async () => {
    mockUser = { funcao: 'Laboratório' }
    telaCaixa()
    await screen.findByText('Caixa #1285')
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
  })
})
