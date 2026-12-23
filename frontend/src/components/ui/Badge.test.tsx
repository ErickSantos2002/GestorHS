import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Badge } from './Badge'

describe('Badge', () => {
  it('success usa a tinta verde e o texto que faz par com ela', () => {
    render(<Badge tone="success">Em dia</Badge>)
    expect(screen.getByText('Em dia')).toHaveClass('bg-tint-success', 'text-on-tint-success')
  })
})
