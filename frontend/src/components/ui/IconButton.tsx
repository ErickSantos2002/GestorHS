import type { ReactNode } from 'react'
import { cn } from '../../lib/utils'

const NEUTRO = 'text-conteudo-muted bg-surface border-borda hover:text-action hover:border-action'

/** Tons das ações de tabela. O ícone e o rótulo dizem a ação; só excluir tem cor própria. */
const TONES = {
  editar: NEUTRO,
  ver: NEUTRO,
  excluir: 'text-on-tint-danger bg-tint-danger border-danger/30 hover:border-danger',
  neutro: NEUTRO,
  ok: NEUTRO,
  baixar: NEUTRO,
  historico: NEUTRO,
  duplicar: NEUTRO,
} as const

export type IconButtonTone = keyof typeof TONES

/** Botão só de ícone para colunas de ações. O `label` vira tooltip e nome acessível. */
export function IconButton({
  label,
  tone = 'neutro',
  onClick,
  children,
  className,
  disabled,
}: {
  label: string
  tone?: IconButtonTone
  onClick: () => void
  children: ReactNode
  className?: string
  disabled?: boolean
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={label}
      aria-label={label}
      className={cn(
        'inline-flex items-center justify-center p-1.5 rounded-lg border transition-colors',
        'focus:outline-none focus-visible:ring-2 focus-visible:ring-action',
        TONES[tone],
        disabled && 'opacity-50 pointer-events-none',
        className,
      )}
    >
      {children}
    </button>
  )
}

/** Agrupa os IconButton de uma célula de ações. */
export function IconButtonGroup({ children }: { children: ReactNode }) {
  return <div className="flex items-center gap-1.5">{children}</div>
}
