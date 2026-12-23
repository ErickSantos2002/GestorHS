import { type ButtonHTMLAttributes } from 'react'
import { cn } from '../../lib/utils'

type Variant = 'primary' | 'secondary' | 'danger' | 'ghost'

const VARIANTS: Record<Variant, string> = {
  primary: 'bg-action text-on-primary border-action hover:bg-action-hover hover:border-action-hover',
  secondary: 'bg-surface text-conteudo border-borda hover:bg-surface-elevated',
  // danger-600, e nao a cor cheia: branco sobre o 500 da 3,76:1.
  danger: 'bg-danger-600 text-white border-danger-600 hover:bg-danger-700 hover:border-danger-700',
  ghost: 'border-transparent text-conteudo-muted hover:bg-surface-elevated hover:text-conteudo-heading',
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
}

export function Button({ variant = 'primary', className, ...props }: ButtonProps) {
  return (
    <button
      className={cn(
        'flex items-center justify-center gap-2 px-4 py-2 text-sm font-medium rounded-lg border transition-colors',
        'focus:outline-none focus-visible:ring-2 focus-visible:ring-action',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        VARIANTS[variant],
        className,
      )}
      {...props}
    />
  )
}
