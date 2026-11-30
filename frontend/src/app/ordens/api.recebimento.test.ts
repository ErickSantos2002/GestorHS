import { describe, it, expect } from 'vitest'
import { CHECKLIST_ACESSORIOS, CONDICOES_CHEGADA } from './api'

describe('constantes de recebimento', () => {
  it('checklist tem 10 itens (ids 1..9 e 12)', () => {
    expect(CHECKLIST_ACESSORIOS).toHaveLength(10)
    expect(CHECKLIST_ACESSORIOS[0]).toEqual({ id: 1, label: 'Bobinas' })
    expect(CHECKLIST_ACESSORIOS[8]).toEqual({ id: 9, label: 'Nf de Remessa' })
    expect(CHECKLIST_ACESSORIOS[9]).toEqual({ id: 12, label: 'Adaptador de Sopro' })
  })
  it('condições têm 5 opções', () => {
    expect(CONDICOES_CHEGADA).toEqual([
      'Bom estado', 'Com avarias', 'Oxidado', 'Lacrado', 'Sem acessórios',
    ])
  })
})
