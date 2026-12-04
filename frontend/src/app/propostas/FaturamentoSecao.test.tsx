import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'

const buscar = vi.fn()
vi.mock('../empresas/api', () => ({ destinatariosApi: { buscar: (...a: unknown[]) => buscar(...a) } }))

import { FaturamentoSecao } from './FaturamentoSecao'
import {
  camposFaturamento, escolherFaturamento, estadoDaProposta, FATURAMENTO_DESLIGADO, ligarFaturamento,
  problemaFaturamento, type EstadoFaturamento,
} from './faturamento'

const EMPRESA = { tipo: 'empresa', id: 9, nome: 'Rumo Filial', documento: '36312056000552', municipio: 'Curitiba', estado: 'PR', matriz_id: 5, matriz_nome: 'Rumo Matriz' }
const CLIENTE = { tipo: 'cliente', id: 5, nome: 'Rumo Matriz', documento: '08857492000148', municipio: 'Recife', estado: 'PE', matriz_id: null, matriz_nome: null }
const BUSCA_FAT = /Buscar o cadastro de faturamento/

function renderSecao(props: Partial<Parameters<typeof FaturamentoSecao>[0]> = {}) {
  const onLigar = vi.fn()
  const onChange = vi.fn()
  render(
    <FaturamentoSecao ligado={false} valor={null} copia={null} orfa={false}
      destinatario={{ tipo: 'cliente', id: 5 }} onLigar={onLigar} onChange={onChange} {...props} />,
  )
  return { onLigar, onChange }
}

describe('FaturamentoSecao', () => {
  beforeEach(() => {
    buscar.mockReset()
  })

  it('desligado nao mostra a busca e ligar avisa o pai', () => {
    const { onLigar } = renderSecao()
    const caixa = screen.getByLabelText('Faturar em outro CNPJ') as HTMLInputElement
    expect(caixa.checked).toBe(false)
    expect(screen.queryByPlaceholderText(BUSCA_FAT)).toBeNull()
    fireEvent.click(caixa)
    expect(onLigar).toHaveBeenCalledWith(true)
  })

  it('liga e escolhe cadastro -> onChange com {tipo, id} e o resumo', async () => {
    buscar.mockResolvedValue([EMPRESA])
    const { onChange } = renderSecao({ ligado: true })
    fireEvent.change(screen.getByPlaceholderText(BUSCA_FAT), { target: { value: 'rumo' } })
    fireEvent.click(await screen.findByRole('button', { name: /Rumo Filial/ }))
    expect(onChange).toHaveBeenCalledWith(
      { tipo: 'empresa', id: 9 },
      { nome: 'Rumo Filial', documento: '36312056000552', municipio: 'Curitiba', estado: 'PR' },
    )
  })

  it('a busca do faturamento nao oferece cadastrar empresa', async () => {
    buscar.mockResolvedValue([])
    renderSecao({ ligado: true })
    fireEvent.change(screen.getByPlaceholderText(BUSCA_FAT), { target: { value: '36.312.056/0005-52' } })
    expect(await screen.findByText('Nenhum cliente ou empresa encontrado.')).toBeInTheDocument()
    expect(screen.queryByText(/Cadastrar empresa/)).toBeNull()
  })

  it('recusa o proprio destinatario', async () => {
    buscar.mockResolvedValue([CLIENTE])
    const { onChange } = renderSecao({ ligado: true })
    fireEvent.change(screen.getByPlaceholderText(BUSCA_FAT), { target: { value: 'rumo' } })
    fireEvent.click(await screen.findByRole('button', { name: /Rumo Matriz/ }))
    expect(screen.getByText('O faturamento não pode ser o próprio destinatário')).toBeInTheDocument()
    expect(onChange).not.toHaveBeenCalled()
  })

  it('aviso de proprio destinatario some quando o destinatario muda', async () => {
    buscar.mockResolvedValue([CLIENTE])
    const props = {
      ligado: true, valor: null, copia: null, orfa: false, onLigar: vi.fn(), onChange: vi.fn(),
    }
    const { rerender } = render(<FaturamentoSecao {...props} destinatario={{ tipo: 'cliente', id: 5 }} />)
    fireEvent.change(screen.getByPlaceholderText(BUSCA_FAT), { target: { value: 'rumo' } })
    fireEvent.click(await screen.findByRole('button', { name: /Rumo Matriz/ }))
    expect(screen.getByText('O faturamento não pode ser o próprio destinatário')).toBeInTheDocument()
    rerender(<FaturamentoSecao {...props} destinatario={{ tipo: 'empresa', id: 9 }} />)
    expect(screen.queryByText('O faturamento não pode ser o próprio destinatário')).toBeNull()
  })

  it('escolhido mostra o resumo so de leitura e trocar limpa a escolha', () => {
    const { onChange } = renderSecao({
      ligado: true, valor: { tipo: 'empresa', id: 9 },
      copia: { nome: 'Rumo Filial', documento: '36312056000552', municipio: 'Curitiba', estado: 'PR' },
    })
    expect(screen.getByText('Rumo Filial')).toBeInTheDocument()
    expect(screen.getByText(/36\.312\.056\/0005-52/)).toBeInTheDocument()
    expect(screen.getByText(/Curitiba\/PR/)).toBeInTheDocument()
    expect(screen.queryByPlaceholderText(BUSCA_FAT)).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Trocar' }))
    expect(onChange).toHaveBeenCalledWith(null)
  })

  it('orfa mostra o aviso e a busca', () => {
    renderSecao({
      ligado: true, orfa: true,
      copia: { nome: 'Antiga Ltda', documento: '36312056000552', municipio: null, estado: null },
    })
    expect(screen.getByText('O cadastro de faturamento não existe mais — escolha outro ou desligue')).toBeInTheDocument()
    expect(screen.getByText('Antiga Ltda')).toBeInTheDocument()
    expect(screen.getByPlaceholderText(BUSCA_FAT)).toBeInTheDocument()
  })
})

describe('faturamento (regras)', () => {
  const orfa: EstadoFaturamento = {
    ligado: true, valor: null, orfa: true,
    copia: { nome: 'Antiga', documento: null, municipio: null, estado: null },
  }

  it('desligado manda faturamento null', () => {
    expect(camposFaturamento(FATURAMENTO_DESLIGADO)).toEqual({ faturamento: null })
  })

  it('ligado com escolha manda {tipo, id}', () => {
    const e = escolherFaturamento({ tipo: 'empresa', id: 9 })
    expect(camposFaturamento(e)).toEqual({ faturamento: { tipo: 'empresa', id: 9 } })
  })

  it('orfa sem toque nao envia o campo', () => {
    expect('faturamento' in camposFaturamento(orfa)).toBe(false)
    expect(problemaFaturamento(orfa, { tipo: 'cliente', id: 5 }, { editando: true })).toBeNull()
  })

  it('orfa fora da edicao (criar/duplicar) exige escolha: omitir no POST seria sem faturamento', () => {
    expect(problemaFaturamento(orfa, { tipo: 'cliente', id: 5 }, { editando: false })).toBe('Escolha o cadastro de faturamento')
  })

  it('orfa desligada manda null; orfa com nova escolha manda a escolha', () => {
    expect(orfa.orfa).toBe(true)
    expect(camposFaturamento(ligarFaturamento(false))).toEqual({ faturamento: null })
    expect(camposFaturamento(escolherFaturamento({ tipo: 'cliente', id: 7 }))).toEqual({ faturamento: { tipo: 'cliente', id: 7 } })
  })

  it('ligado sem escolha bloqueia salvar', () => {
    expect(problemaFaturamento(ligarFaturamento(true), null, { editando: false })).toBe('Escolha o cadastro de faturamento')
  })

  it('faturamento igual ao destinatario bloqueia salvar', () => {
    const e = escolherFaturamento({ tipo: 'cliente', id: 5 })
    expect(problemaFaturamento(e, { tipo: 'cliente', id: 5 }, { editando: false })).toBe('O faturamento não pode ser o próprio destinatário')
    expect(problemaFaturamento(e, { tipo: 'empresa', id: 5 }, { editando: false })).toBeNull()
  })

  it('estado da proposta: vinculada, orfa e sem faturamento', () => {
    const copia = {
      tipo: 'empresa' as const, id: 9, nome: 'Rumo Filial', documento: '36312056000552', cep: null, endereco: null,
      numero: null, complemento: null, bairro: null, municipio: 'Curitiba', estado: 'PR', email: null, telefone: null,
    }
    expect(estadoDaProposta({ faturamento: copia, faturar_cliente: null, faturar_empresa: 9 })).toEqual({
      ligado: true, valor: { tipo: 'empresa', id: 9 }, orfa: false,
      copia: { nome: 'Rumo Filial', documento: '36312056000552', municipio: 'Curitiba', estado: 'PR' },
    })
    expect(estadoDaProposta({ faturamento: copia, faturar_cliente: null, faturar_empresa: null }).orfa).toBe(true)
    expect(estadoDaProposta({})).toEqual(FATURAMENTO_DESLIGADO)
  })
})
