/// <reference types="node" />
/**
 * Os tokens do Design System da H&S sao copia fiel do oficial. Mudanca de token
 * acontece la e desce por nova copia, com o SHA-256 novo no ORIGEM.md.
 */
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const DIR = resolve(process.cwd(), 'src/design-system')
const registrados = () =>
  [...readFileSync(resolve(DIR, 'ORIGEM.md'), 'utf8').matchAll(/^\| `([^`]+)` \| `([0-9a-f]{64})` \|$/gm)]

describe('design system da H&S', () => {
  it('o ORIGEM.md registra os sete arquivos', () => {
    expect(registrados().map((l) => l[1]).sort()).toEqual([
      'styles.css', 'tokens/base.css', 'tokens/colors.css', 'tokens/motion.css',
      'tokens/shape.css', 'tokens/spacing.css', 'tokens/typography.css',
    ])
  })

  it('cada arquivo bate com o hash registrado', () => {
    for (const [, arquivo, hash] of registrados()) {
      const calculado = createHash('sha256').update(readFileSync(resolve(DIR, arquivo))).digest('hex')
      expect(calculado, arquivo).toBe(hash)
    }
  })
})
