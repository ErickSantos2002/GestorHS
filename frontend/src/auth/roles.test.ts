import { describe, it, expect } from 'vitest'
import {
  isAdmin,
  podeAbrirOS,
  podeSepararCaixa,
  podeRegistrarContato,
  podeAtenderSolicitacao,
  podeGerenciarPropostas,
  podeVerPropostas,
  isConsulta,
  podeVerProdutos,
  podeAvancarCaixa,
  podeMarcarSemConserto,
  podeEditarTipoServico,
  podeRegistrarManutencao,
  podeFaturarProposta,
  podeDesfaturarProposta,
  FUNCAO_RESPONSAVEL_POR_FASE,
  FUNCAO_EXPEDICAO,
  FUNCAO_LABORATORIO,
  FUNCAO_COMERCIAL,
  FUNCAO_FINANCEIRO,
} from './roles'
import { type User } from './AuthContext'

const admin: User = { id: 1, nome: null, email: 'a@hs.com', funcao_id: 1, funcao: 'Administrador' }
const comum: User = { id: 2, nome: null, email: 'b@hs.com', funcao_id: 2, funcao: 'Expedição' }

describe('isAdmin', () => {
  it('true para Administrador', () => expect(isAdmin(admin)).toBe(true))
  it('false para outra função', () => expect(isAdmin(comum)).toBe(false))
  it('false para null', () => expect(isAdmin(null)).toBe(false))
})

function u(funcao: string | null): User {
  return { id: 1, nome: 'x', email: 'x@hs.com', funcao } as User
}

describe('auth/roles — podeAbrirOS', () => {
  it('admin pode', () => expect(podeAbrirOS(u('Administrador'))).toBe(true))
  it('Expedição pode', () => expect(podeAbrirOS(u('Expedição'))).toBe(true))
  it('Laboratório não pode', () => expect(podeAbrirOS(u('Laboratório'))).toBe(false))
  it('null não pode', () => expect(podeAbrirOS(null)).toBe(false))
})

describe('auth/roles — podeSepararCaixa', () => {
  it('Expedição e admin nas fases 4, 5 e 6', () => {
    for (const f of [4, 5, 6]) {
      expect(podeSepararCaixa(u('Expedição'), f)).toBe(true)
      expect(podeSepararCaixa(u('Administrador'), f)).toBe(true)
    }
  })
  it('do Financeiro em diante, arquivada ou outra funcao: nao', () => {
    for (const f of [10, 7, 8, null]) expect(podeSepararCaixa(u('Administrador'), f)).toBe(false)
    expect(podeSepararCaixa(u('Laboratório'), 6)).toBe(false)
    expect(podeSepararCaixa(null, 6)).toBe(false)
  })
})

describe('auth/roles — podeRegistrarContato', () => {
  it('podeRegistrarContato: admin e Comercial sim, outros não', () => {
    expect(podeRegistrarContato(u('Administrador'))).toBe(true)
    expect(podeRegistrarContato(u('Comercial Pós-Vendas'))).toBe(true)
    expect(podeRegistrarContato(u('Laboratório'))).toBe(false)
    expect(podeRegistrarContato(null)).toBe(false)
  })
})

describe('auth/roles — podeAtenderSolicitacao', () => {
  it('podeAtenderSolicitacao: admin e Comercial sim, outros não', () => {
    expect(podeAtenderSolicitacao(u('Administrador'))).toBe(true)
    expect(podeAtenderSolicitacao(u('Comercial Pós-Vendas'))).toBe(true)
    expect(podeAtenderSolicitacao(u('Laboratório'))).toBe(false)
    expect(podeAtenderSolicitacao(null)).toBe(false)
  })
})

describe('auth/roles — podeGerenciarPropostas', () => {
  it('podeGerenciarPropostas: admin e Comercial sim, outros não', () => {
    expect(podeGerenciarPropostas(u('Administrador'))).toBe(true)
    expect(podeGerenciarPropostas(u('Comercial Pós-Vendas'))).toBe(true)
    expect(podeGerenciarPropostas(u('Laboratório'))).toBe(false)
    expect(podeGerenciarPropostas(null)).toBe(false)
  })

  it('Financeiro tambem pode gerenciar propostas', () => {
    expect(podeGerenciarPropostas(u('Financeiro'))).toBe(true)
    expect(podeGerenciarPropostas(u('Laboratório'))).toBe(false)
  })
})

describe('auth/roles — podeAvancarCaixa', () => {
  it('mapa FUNCAO_RESPONSAVEL_POR_FASE tem os valores corretos', () => {
    expect(FUNCAO_RESPONSAVEL_POR_FASE[4]).toBe(FUNCAO_EXPEDICAO)
    expect(FUNCAO_RESPONSAVEL_POR_FASE[5]).toBe(FUNCAO_LABORATORIO)
    expect(FUNCAO_RESPONSAVEL_POR_FASE[6]).toBe(FUNCAO_COMERCIAL)
    expect(FUNCAO_RESPONSAVEL_POR_FASE[7]).toBe(FUNCAO_EXPEDICAO)
    expect(FUNCAO_RESPONSAVEL_POR_FASE[10]).toBe(FUNCAO_FINANCEIRO)
    expect(FUNCAO_RESPONSAVEL_POR_FASE[6]).toBe('Comercial Pós-Vendas')
  })

  it('admin pode avançar em qualquer fase', () => {
    expect(podeAvancarCaixa(u('Administrador'), 4)).toBe(true)
    expect(podeAvancarCaixa(u('Administrador'), 5)).toBe(true)
    expect(podeAvancarCaixa(u('Administrador'), 6)).toBe(true)
    expect(podeAvancarCaixa(u('Administrador'), 7)).toBe(true)
    expect(podeAvancarCaixa(u('Administrador'), 10)).toBe(true)
  })

  it('Expedição pode avançar nas fases 4 e 7', () => {
    expect(podeAvancarCaixa(u('Expedição'), 4)).toBe(true)
    expect(podeAvancarCaixa(u('Expedição'), 7)).toBe(true)
    expect(podeAvancarCaixa(u('Expedição'), 5)).toBe(false)
    expect(podeAvancarCaixa(u('Expedição'), 6)).toBe(false)
    expect(podeAvancarCaixa(u('Expedição'), 10)).toBe(false)
  })

  it('Laboratório pode avançar na fase 5', () => {
    expect(podeAvancarCaixa(u('Laboratório'), 5)).toBe(true)
    expect(podeAvancarCaixa(u('Laboratório'), 4)).toBe(false)
    expect(podeAvancarCaixa(u('Laboratório'), 6)).toBe(false)
    expect(podeAvancarCaixa(u('Laboratório'), 7)).toBe(false)
    expect(podeAvancarCaixa(u('Laboratório'), 10)).toBe(false)
  })

  it('Comercial Pós-Vendas pode avançar na fase 6', () => {
    expect(podeAvancarCaixa(u('Comercial Pós-Vendas'), 6)).toBe(true)
    expect(podeAvancarCaixa(u('Comercial Pós-Vendas'), 4)).toBe(false)
    expect(podeAvancarCaixa(u('Comercial Pós-Vendas'), 5)).toBe(false)
    expect(podeAvancarCaixa(u('Comercial Pós-Vendas'), 7)).toBe(false)
    expect(podeAvancarCaixa(u('Comercial Pós-Vendas'), 10)).toBe(false)
  })

  it('Financeiro pode avançar na fase 10', () => {
    expect(podeAvancarCaixa(u('Financeiro'), 10)).toBe(true)
    expect(podeAvancarCaixa(u('Financeiro'), 4)).toBe(false)
    expect(podeAvancarCaixa(u('Financeiro'), 5)).toBe(false)
    expect(podeAvancarCaixa(u('Financeiro'), 6)).toBe(false)
    expect(podeAvancarCaixa(u('Financeiro'), 7)).toBe(false)
  })

  it('outra função não pode avançar em nenhuma fase', () => {
    expect(podeAvancarCaixa(u('Qualidade'), 4)).toBe(false)
    expect(podeAvancarCaixa(u('Qualidade'), 5)).toBe(false)
    expect(podeAvancarCaixa(u('Suporte'), 6)).toBe(false)
  })

  it('usuario sem sessao (null) não pode avançar', () => {
    expect(podeAvancarCaixa(null, 4)).toBe(false)
    expect(podeAvancarCaixa(null, 5)).toBe(false)
    expect(podeAvancarCaixa(null, 6)).toBe(false)
  })

  it('fase null: admin ainda passa (por isAdmin), outros não', () => {
    // Admin sempre passa, até com fase nula
    expect(podeAvancarCaixa(u('Administrador'), null)).toBe(true)
    // Não-admin com fase nula retorna false
    expect(podeAvancarCaixa(u('Laboratório'), null)).toBe(false)
    expect(podeAvancarCaixa(null, null)).toBe(false)
  })
})

describe('auth/roles — podeMarcarSemConserto', () => {
  it('admin pode marcar sem conserto', () => {
    expect(podeMarcarSemConserto(u('Administrador'))).toBe(true)
  })

  it('Laboratório pode marcar sem conserto', () => {
    expect(podeMarcarSemConserto(u('Laboratório'))).toBe(true)
  })

  it('outras funcoes não podem marcar sem conserto', () => {
    expect(podeMarcarSemConserto(u('Expedição'))).toBe(false)
    expect(podeMarcarSemConserto(u('Comercial Pós-Vendas'))).toBe(false)
    expect(podeMarcarSemConserto(u('Financeiro'))).toBe(false)
    expect(podeMarcarSemConserto(u('Qualidade'))).toBe(false)
  })

  it('usuario sem sessao (null) não pode marcar sem conserto', () => {
    expect(podeMarcarSemConserto(null)).toBe(false)
  })
})

describe('auth/roles — podeFaturarProposta', () => {
  it('Financeiro pode faturar', () => expect(podeFaturarProposta(u('Financeiro'))).toBe(true))
  it('Admin pode faturar', () => expect(podeFaturarProposta(u('Administrador'))).toBe(true))
  it('Comercial Pós-Vendas não pode faturar', () => expect(podeFaturarProposta(u('Comercial Pós-Vendas'))).toBe(false))
  it('null não pode faturar', () => expect(podeFaturarProposta(null)).toBe(false))
})

describe('auth/roles — podeDesfaturarProposta', () => {
  it('Admin pode desfaturar', () => expect(podeDesfaturarProposta(u('Administrador'))).toBe(true))
  // Desfazer era exclusivo do Admin ate 04/09/2026: quem marca o faturamento e'
  // quem descobre o engano, entao desfaz tambem.
  it('Financeiro pode desfaturar', () => expect(podeDesfaturarProposta(u('Financeiro'))).toBe(true))
  it('Comercial Pós-Vendas não pode desfaturar', () => expect(podeDesfaturarProposta(u('Comercial Pós-Vendas'))).toBe(false))
  it('null não pode desfaturar', () => expect(podeDesfaturarProposta(null)).toBe(false))
})

describe('auth/roles — podeEditarTipoServico', () => {
  // So durante o laboratorio: depois dele a OS ja emitiu certificado e seguiu
  // para cobranca, e trocar o tipo mudaria o que foi cobrado e o que foi emitido.
  it('laboratório edita na fase 5', () => {
    expect(podeEditarTipoServico({ funcao: 'Laboratório' } as never, 5)).toBe(true)
  })

  it('admin também edita na fase 5', () => {
    expect(podeEditarTipoServico({ funcao: 'Administrador' } as never, 5)).toBe(true)
  })

  it('laboratório não edita fora da fase 5', () => {
    for (const fase of [4, 6, 7, 8, 9]) {
      expect(podeEditarTipoServico({ funcao: 'Laboratório' } as never, fase)).toBe(false)
    }
  })

  it('outra função não edita nem na fase 5', () => {
    expect(podeEditarTipoServico({ funcao: 'Financeiro' } as never, 5)).toBe(false)
    expect(podeEditarTipoServico(null, 5)).toBe(false)
  })

  it('fase desconhecida não libera', () => {
    expect(podeEditarTipoServico({ funcao: 'Laboratório' } as never, null)).toBe(false)
  })
})

describe('auth/roles — podeRegistrarManutencao', () => {
  it('laboratório registra do laboratório em diante', () => {
    for (const fase of [5, 6, 10, 7, 8]) {
      expect(podeRegistrarManutencao({ funcao: 'Laboratório' } as never, fase)).toBe(true)
    }
  })

  // Regressão: o Financeiro é o id 10 e ficava de fora da lista [5, 6, 7, 8],
  // deixando a OS sem botão justamente na fase por onde toda OS passa.
  it('financeiro (fase 10) registra', () => {
    expect(podeRegistrarManutencao({ funcao: 'Laboratório' } as never, 10)).toBe(true)
    expect(podeRegistrarManutencao({ funcao: 'Administrador' } as never, 10)).toBe(true)
  })

  it('admin também registra', () => {
    expect(podeRegistrarManutencao({ funcao: 'Administrador' } as never, 5)).toBe(true)
  })

  it('fora da janela não registra', () => {
    for (const fase of [4, 9]) {
      expect(podeRegistrarManutencao({ funcao: 'Laboratório' } as never, fase)).toBe(false)
    }
    expect(podeRegistrarManutencao({ funcao: 'Laboratório' } as never, null)).toBe(false)
  })

  it('outra função não registra', () => {
    expect(podeRegistrarManutencao({ funcao: 'Financeiro' } as never, 5)).toBe(false)
    expect(podeRegistrarManutencao(null, 5)).toBe(false)
  })
})

describe('auth/roles — podeVerPropostas', () => {
  const u = (funcao: string | null): User => ({ id: 9, nome: null, email: 'x@hs.com', funcao_id: 9, funcao })
  it.each(['Administrador', 'Comercial Pós-Vendas', 'Financeiro', 'Expedição'])('%s pode', (f) =>
    expect(podeVerPropostas(u(f))).toBe(true))
  it('Laboratório não pode', () => expect(podeVerPropostas(u('Laboratório'))).toBe(false))
  it('null não pode', () => expect(podeVerPropostas(null)).toBe(false))
})

describe('auth/roles — Consulta', () => {
  const u = (funcao: string | null): User => ({ id: 9, nome: null, email: 'x@hs.com', funcao_id: 9, funcao })
  it('isConsulta só para a função Consulta', () => {
    expect(isConsulta(u('Consulta'))).toBe(true)
    expect(isConsulta(u('Expedição'))).toBe(false)
    expect(isConsulta(null)).toBe(false)
  })
  it('Consulta vê Produtos; Expedição não', () => {
    expect(podeVerProdutos(u('Consulta'))).toBe(true)
    expect(podeVerProdutos(u('Financeiro'))).toBe(true)
    expect(podeVerProdutos(u('Expedição'))).toBe(false)
  })
  it('Consulta não vê Propostas', () => expect(podeVerPropostas(u('Consulta'))).toBe(false))
})
