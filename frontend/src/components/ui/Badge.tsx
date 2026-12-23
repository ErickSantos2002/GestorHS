import { type ReactNode } from 'react'
import { cn } from '../../lib/utils'

/** Azul (`primary`) e categoria ou acao; verde (`success`) e status bom. */
export type Tone = 'primary' | 'success' | 'danger' | 'warning' | 'info' | 'neutral'

const TONES: Record<Tone, string> = {
  primary: 'bg-tint-primary text-on-tint-primary border-action-tint-border',
  success: 'bg-tint-success text-on-tint-success border-success/30',
  danger: 'bg-tint-danger text-on-tint-danger border-danger/30',
  warning: 'bg-tint-warning text-on-tint-warning border-warning/30',
  info: 'bg-tint-info text-on-tint-info border-info/30',
  neutral: 'bg-tint-neutral text-on-tint-neutral border-borda',
}

export function Badge({ tone = 'neutral', children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={cn('inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap', TONES[tone])}>
      {children}
    </span>
  )
}
