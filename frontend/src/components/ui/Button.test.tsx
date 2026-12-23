import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Button } from './Button'

describe('Button', () => {
  it('primario usa a cor de acao e nao encolhe ao clicar', () => {
    render(<Button>Salvar</Button>)
    const b = screen.getByRole('button', { name: 'Salvar' })
    expect(b).toHaveClass('bg-action', 'text-on-primary', 'hover:bg-action-hover')
    expect(b.className).not.toContain('active:scale')
  })
})
