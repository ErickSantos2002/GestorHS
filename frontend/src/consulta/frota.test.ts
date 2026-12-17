import { describe, expect, it } from 'vitest'
import { comBaixar, nomeAparelho, filtrarFrota, ordenarPorStatus, paginar, paginasVisiveis, separarCertificados } from './frota'
import type { Aparelho, CertItem } from './api'

function ap(id: number, over: Partial<Aparelho> = {}): Aparelho {
  return {
    id, descricao: 'Mark X', serie: `S${id}`, patrimonio: null, ult_calibragem: null,
    prox_calibragem: null, status: 'em_dia', certificados: [], ...over,
  }
}

describe('ordenarPorStatus', () => {
  it('vencido, vencendo, em dia, sem data — estavel dentro do grupo', () => {
    const r = ordenarPorStatus([
      ap(1, { status: 'sem_data' }), ap(2, { status: 'em_dia' }), ap(3, { status: 'vencido' }),
      ap(4, { status: 'vencendo' }), ap(5, { status: 'vencido' }),
    ])
    expect(r.map((a) => a.id)).toEqual([3, 5, 4, 2, 1])
  })
})

describe('filtrarFrota', () => {
  const frota = [
    ap(1, { serie: 'ARZK-0042', status: 'vencido' }),
    ap(2, { serie: 'B99', patrimonio: 'PAT-7', status: 'em_dia' }),
    ap(3, { serie: null, status: 'vencido' }),
  ]
  it('sem filtro devolve tudo', () => {
    expect(filtrarFrota(frota, { status: null, termo: '' })).toHaveLength(3)
  })
  it('por status', () => {
    expect(filtrarFrota(frota, { status: 'vencido', termo: '' }).map((a) => a.id)).toEqual([1, 3])
  })
  it('termo casa serie ou patrimonio, sem diferenciar maiuscula e ignorando espacos', () => {
    expect(filtrarFrota(frota, { status: null, termo: ' arzk ' }).map((a) => a.id)).toEqual([1])
    expect(filtrarFrota(frota, { status: null, termo: 'pat-7' }).map((a) => a.id)).toEqual([2])
  })
  it('status e termo juntos', () => {
    expect(filtrarFrota(frota, { status: 'em_dia', termo: 'arzk' })).toEqual([])
  })
})

describe('paginar', () => {
  const itens = Array.from({ length: 23 }, (_, i) => i + 1)
  it('fatia de 9 em 9 por padrao', () => {
    expect(paginar(itens, 1)).toEqual({ itens: [1, 2, 3, 4, 5, 6, 7, 8, 9], total: 23, pagina: 1, paginas: 3 })
    expect(paginar(itens, 3).itens).toEqual([19, 20, 21, 22, 23])
  })
  it('aceita outro tamanho', () => {
    expect(paginar(itens, 2, 18).itens).toEqual([19, 20, 21, 22, 23])
  })
  it('pagina alem do fim cai na ultima, e antes do inicio na primeira', () => {
    expect(paginar(itens, 9).pagina).toBe(3)
    expect(paginar(itens, 0).pagina).toBe(1)
  })
  it('lista vazia tem uma pagina vazia', () => {
    expect(paginar([], 1)).toEqual({ itens: [], total: 0, pagina: 1, paginas: 1 })
  })
})

describe('separarCertificados', () => {
  const c = (tipo: string, data: string): CertItem => ({ tipo, data, numero: null, url: null })
  it('o mais recente de cada tipo fica visivel, o resto vai para anteriores', () => {
    const certs = [c('calibracao', '2026-07-01'), c('manutencao', '2026-05-01'),
      c('calibracao', '2025-07-01'), c('calibracao', '2024-07-01')]
    const r = separarCertificados(certs)
    expect(r.recentes).toEqual([certs[0], certs[1]])
    expect(r.anteriores).toEqual([certs[2], certs[3]])
  })
  it('sem certificados', () => {
    expect(separarCertificados([])).toEqual({ recentes: [], anteriores: [] })
  })
})

describe('paginasVisiveis', () => {
  it('ate 7 paginas lista todas', () => {
    expect(paginasVisiveis(1, 1)).toEqual([1])
    expect(paginasVisiveis(4, 7)).toEqual([1, 2, 3, 4, 5, 6, 7])
  })
  it('no comeco, no meio e no fim', () => {
    expect(paginasVisiveis(1, 25)).toEqual([1, 2, '…', 25])
    expect(paginasVisiveis(12, 25)).toEqual([1, '…', 11, 12, 13, '…', 25])
    expect(paginasVisiveis(25, 25)).toEqual([1, '…', 24, 25])
  })
  it('sem reticencia para um buraco de uma pagina so', () => {
    expect(paginasVisiveis(3, 25)).toEqual([1, 2, 3, 4, '…', 25])
  })
})

describe('comBaixar', () => {
  it('acrescenta baixar=1 com o separador certo', () => {
    expect(comBaixar('https://x/a.pdf?t=1')).toBe('https://x/a.pdf?t=1&baixar=1')
    expect(comBaixar('https://x/a.pdf')).toBe('https://x/a.pdf?baixar=1')
  })
})

describe('nomeAparelho', () => {
  it('encurta o modulo do Phoebus, sem depender de caixa ou espacos', () => {
    expect(nomeAparelho('Módulo de Calibração do Bafômetro Automatizado PHOEBUS')).toBe('Módulo de Calibração Phoebus')
    expect(nomeAparelho(' módulo de calibração do  bafômetro automatizado phoebus ')).toBe('Módulo de Calibração Phoebus')
  })
  it('mantem os demais e cai em Aparelho sem nome', () => {
    expect(nomeAparelho('IBlow 10')).toBe('IBlow 10')
    expect(nomeAparelho(null)).toBe('Aparelho')
  })
})
