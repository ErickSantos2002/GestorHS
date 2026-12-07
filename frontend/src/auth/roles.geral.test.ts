import { describe, it, expect } from 'vitest'
import { podeCancelarCaixa, podeCancelarOS, podeGerenciarCertificadosGerais } from './roles'

const u = (funcao: string | null) => ({ funcao }) as never

describe('podeGerenciarCertificadosGerais', () => {
  it('libera admin, laboratorio e qualidade', () => {
    expect(podeGerenciarCertificadosGerais(u('Administrador'))).toBe(true)
    expect(podeGerenciarCertificadosGerais(u('Laboratório'))).toBe(true)
    expect(podeGerenciarCertificadosGerais(u('Qualidade'))).toBe(true)
  })
  it('bloqueia outras funcoes e null', () => {
    expect(podeGerenciarCertificadosGerais(u('Comercial Pós-Vendas'))).toBe(false)
    expect(podeGerenciarCertificadosGerais(null)).toBe(false)
  })
})

describe('podeCancelarOS', () => {
  it('libera Administrador, Laboratorio e Expedicao', () => {
    expect(podeCancelarOS(u('Administrador'), 5)).toBe(true)
    expect(podeCancelarOS(u('Laboratório'), 5)).toBe(true)
    expect(podeCancelarOS(u('Expedição'), 5)).toBe(true)
  })
  it('bloqueia as demais funcoes e null', () => {
    expect(podeCancelarOS(u('Comercial Pós-Vendas'), 5)).toBe(false)
    expect(podeCancelarOS(u('Financeiro'), 5)).toBe(false)
    expect(podeCancelarOS(null, 5)).toBe(false)
  })
  it('so em fase ativa — cancelada e finalizada ja passaram do ponto', () => {
    expect(podeCancelarOS(u('Administrador'), 10)).toBe(true)
    expect(podeCancelarOS(u('Administrador'), 9)).toBe(false)
    expect(podeCancelarOS(u('Administrador'), 8)).toBe(false)
    expect(podeCancelarOS(u('Administrador'), null)).toBe(false)
  })
})

describe('podeCancelarCaixa', () => {
  it('expedicao cancela em qualquer fase ativa', () => {
    for (const fase of [4, 5, 6, 10, 7]) {
      expect(podeCancelarCaixa(u('Expedição'), fase)).toBe(true)
    }
  })
  it('expedicao nao cancela caixa finalizada, cancelada ou arquivada', () => {
    expect(podeCancelarCaixa(u('Expedição'), 8)).toBe(false)
    expect(podeCancelarCaixa(u('Expedição'), 9)).toBe(false)
    expect(podeCancelarCaixa(u('Expedição'), null)).toBe(false)
  })
  it('demais funcoes seguem a funcao da fase', () => {
    expect(podeCancelarCaixa(u('Laboratório'), 5)).toBe(true)
    expect(podeCancelarCaixa(u('Laboratório'), 4)).toBe(false)
    expect(podeCancelarCaixa(u('Administrador'), 6)).toBe(true)
    expect(podeCancelarCaixa(null, 4)).toBe(false)
  })
})
