import { describe, expect, it } from 'vitest'
import { enderecosPorRegistro, linhaEndereco, type RegistroHistorico } from './historico'

function reg(
  id: number, alteracoes: RegistroHistorico['alteracoes'], acao: RegistroHistorico['acao'] = 'alterado',
  absorvido_de: number | null = null,
): RegistroHistorico {
  return { id, acao, quando: '2026-11-25T10:00:00', usuario_nome: 'Ana', origem: 'tela', alteracoes, absorvido_de }
}

describe('linhaEndereco', () => {
  it('devolve travessao sem nenhuma parte', () => {
    expect(linhaEndereco({})).toBe('—')
  })
  it('monta o formato completo pulando partes vazias', () => {
    expect(linhaEndereco({
      endereco: 'Rua A', numero: '10', complemento: 'sala 2', bairro: 'Centro',
      municipio: 'Vitória', estado: 'ES', cep: '29000-000',
    })).toBe('Rua A, 10 sala 2 - Centro, Vitória/ES CEP 29000-000')
  })
})

describe('enderecosPorRegistro', () => {
  it('reconstroi o antes a partir do atual, sem registro criado', () => {
    const atual = { endereco: 'Av B', numero: '2500', municipio: 'Serra', estado: 'ES' }
    const m = enderecosPorRegistro(atual, [
      reg(1, { endereco: ['Rua A', 'Av B'], municipio: ['Vitória', 'Serra'] }),
    ])
    expect(m.get(1)).toEqual({ antes: 'Rua A, 2500, Vitória/ES', depois: 'Av B, 2500, Serra/ES' })
  })

  it('encadeia duas mudancas', () => {
    const atual = { endereco: 'Rua C', estado: 'ES' }
    const m = enderecosPorRegistro(atual, [
      reg(2, { endereco: ['Rua B', 'Rua C'] }),
      reg(1, { endereco: ['Rua A', 'Rua B'] }),
    ])
    expect(m.get(2)?.antes).toBe('Rua B, ES')
    expect(m.get(2)?.antes).toBe(m.get(1)?.depois)
    expect(m.get(1)?.antes).toBe('Rua A, ES')
  })

  it('ignora registro sem campo de endereco', () => {
    const m = enderecosPorRegistro({ endereco: 'X' }, [reg(1, { email: ['a', 'b'] })])
    expect(m.size).toBe(0)
  })

  it('criado nao tem antes; unificado nao tem depois nem mexe no estado', () => {
    const atual = { endereco: 'Rua C' }
    const m = enderecosPorRegistro(atual, [
      reg(3, { endereco: ['Rua Z', null] }, 'unificado'),
      reg(2, { endereco: ['Rua B', 'Rua C'] }),
      reg(1, { endereco: [null, 'Rua B'] }, 'criado'),
    ])
    expect(m.get(3)).toEqual({ antes: 'Rua Z', depois: null })
    expect(m.get(2)).toEqual({ antes: 'Rua B', depois: 'Rua C' })
    expect(m.get(1)).toEqual({ antes: null, depois: 'Rua B' })
  })

  it('excluido nao aparece', () => {
    expect(enderecosPorRegistro({}, [reg(1, { endereco: ['A', null] }, 'excluido')]).size).toBe(0)
  })

  it('historico do absorvido anda na trilha dele e nao contamina a do sobrevivente', () => {
    const atual = { endereco: 'Rua Nova', municipio: 'Serra' }
    const m = enderecosPorRegistro(atual, [
      reg(5, { endereco: ['Rua Abs 2', null], municipio: ['Cariacica', null] }, 'unificado', 9),
      reg(4, { endereco: ['Rua Abs 1', 'Rua Abs 2'] }, 'alterado', 9),
      reg(3, { endereco: [null, 'Rua Abs 1'], municipio: [null, 'Cariacica'] }, 'criado', 9),
      reg(2, { endereco: ['Rua Velha', 'Rua Nova'] }),
      reg(1, { endereco: [null, 'Rua Velha'], municipio: [null, 'Serra'] }, 'criado'),
    ])
    expect(m.get(5)).toEqual({ antes: 'Rua Abs 2, Cariacica', depois: null })
    expect(m.get(4)).toEqual({ antes: 'Rua Abs 1, Cariacica', depois: 'Rua Abs 2, Cariacica' })
    expect(m.get(3)).toEqual({ antes: null, depois: 'Rua Abs 1, Cariacica' })
    expect(m.get(2)).toEqual({ antes: 'Rua Velha, Serra', depois: 'Rua Nova, Serra' })
    expect(m.get(1)).toEqual({ antes: null, depois: 'Rua Velha, Serra' })
  })

  it('registro do absorvido sem trilha semeada mostra so o proprio diff', () => {
    const m = enderecosPorRegistro({ endereco: 'Rua Nova' }, [
      reg(1, { endereco: ['Rua A', 'Rua B'] }, 'alterado', 9),
    ])
    expect(m.get(1)).toEqual({ antes: 'Rua A', depois: 'Rua B' })
  })
})
