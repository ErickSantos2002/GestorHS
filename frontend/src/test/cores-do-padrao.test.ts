import { describe, expect, it } from 'vitest'

/**
 * Trava contra cor fora do Design System da H&S. As telas usam os nomes da ponte
 * em `src/index.css`; paleta crua, cor antiga e hexadecimal reprovam aqui.
 */
const arquivos = import.meta.glob<string>(['../**/*.{ts,tsx}', '!../**/*.test.{ts,tsx}'], {
  query: '?raw',
  import: 'default',
  eager: true,
})

const PROIBIDO = [
  /\b(?:text|bg|border|ring|divide|from|to|via|placeholder|fill|stroke|accent)-(?:slate|gray|zinc|emerald|green|amber|yellow|orange|sky|blue|cyan|violet|purple|teal|indigo|rose|red)-\d{2,3}\b/,
  /\b(?:bg|to|from)-background\b/,
  /\b(?:border|divide|bg)-border\b/,
  /\b(?:text|bg|border|ring|accent|from|to)-primary\b/,
  /\btext-(?:danger|warning|info|success)\b/,
  /\bbg-(?:danger|warning|info|success)\/\d+/,
  // Tinta ja e translucida no escuro: opacidade por cima a apaga.
  /\b(?:bg-tint-[a-z]+|bg-action-tint)\/\d+/,
  /\bactive:scale-/,
  /\brounded-2xl\b/,
  /\btext-\[(?:9|10|11)px\]/,
  // Com espaco e a prop `dark: boolean`, que pode.
  /\bdark:[a-z]/,
  /#[0-9a-fA-F]{6}\b/,
  /\b(?:rgb|hsl)a?\(/,
]

const EXCECOES: { arquivo: string; trecho: RegExp; motivo: string }[] = [
  { arquivo: 'LoginPage.tsx', trecho: /fill="#(?:f25022|7fba00|00a4ef|ffb900)"/i, motivo: 'logotipo da Microsoft' },
  { arquivo: 'DashboardPage.tsx', trecho: /#6b7280/, motivo: 'fase sem cor no banco' },
  { arquivo: 'FotoLightbox.tsx', trecho: /text-slate-[34]00/, motivo: 'texto claro sobre a foto, nos dois temas' },
  { arquivo: 'Sidebar.tsx', trecho: /text-\[10px\] font-semibold uppercase/, motivo: 'rotulo de grupo do menu' },
]

function foraDoPadrao(arquivo: string, texto: string): string[] {
  return texto.split('\n').flatMap((linha, i) => {
    if (!PROIBIDO.some((r) => r.test(linha))) return []
    if (EXCECOES.some((e) => arquivo.endsWith('/' + e.arquivo) && e.trecho.test(linha))) return []
    return [`${arquivo}:${i + 1}: ${linha.trim()}`]
  })
}

describe('cores do design system', () => {
  it('nenhuma tela usa cor fora do padrao', () => {
    expect(Object.keys(arquivos).length).toBeGreaterThan(100)
    expect(Object.entries(arquivos).flatMap(([a, t]) => foraDoPadrao(a, t))).toEqual([])
  })

  // O base.css oficial pinta todo <a> de azul e o hover herda: sem cor propria, o link pisca de cor.
  it('todo link com classe fixa declara a propria cor', () => {
    const semCor = Object.entries(arquivos).flatMap(([a, t]) =>
      [...t.matchAll(/<(?:Link|NavLink|a)\b[^>]*?\sclassName="([^"]*)"/g)]
        .filter((m) => !/(?:^|\s)text-(?:conteudo|action|on-)/.test(m[1]))
        .map((m) => `${a}: ${m[1]}`))
    expect(semCor).toEqual([])
  })

  it('opcao marcada usa a borda forte: a clara some no tema claro', () => {
    const fracas = Object.entries(arquivos).flatMap(([a, t]) =>
      t.split('\n').filter((l) => /\? '[^']*border-action-tint-border/.test(l)).map((l) => `${a}: ${l.trim()}`))
    expect(fracas).toEqual([])
  })

  it('link dentro do aviso de erro usa a cor do aviso', () => {
    const modal = Object.entries(arquivos).find(([a]) => a.endsWith('/AbrirOSModal.tsx'))![1]
    const botao = modal.slice(0, modal.indexOf('Ver OS atual')).split('className=').pop()
    expect(botao).toContain('text-on-tint-danger')
  })

  it('a trava acusa a cor antiga e aceita a nova', () => {
    expect(foraDoPadrao('x/A.tsx', "'hover:text-slate-100'")).toHaveLength(1)
    expect(foraDoPadrao('x/A.tsx', "'bg-primary/10'")).toHaveLength(1)
    expect(foraDoPadrao('x/A.tsx', "'text-conteudo-heading bg-tint-danger border-danger/30'")).toEqual([])
  })
})
