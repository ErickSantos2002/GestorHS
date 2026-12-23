import { type ReactNode } from 'react'
import { cn } from '../../lib/utils'

interface StatCardProps {
  label: string
  value: ReactNode
  icon: ReactNode
  color: string
  sub?: string
}

export function StatCard({ label, value, icon, color, sub }: StatCardProps) {
  return (
    <div className="h-full rounded-xl bg-surface border border-borda p-7 flex items-center gap-5">
      <div className={cn('w-16 h-16 rounded-xl flex items-center justify-center shrink-0', color)}>{icon}</div>
      <div className="min-w-0">
        <p className="text-4xl font-extrabold text-conteudo-heading leading-none">{value}</p>
        <p className="text-sm text-conteudo-muted mt-2 font-medium">{label}</p>
        {sub && <p className="text-xs text-conteudo-muted mt-1">{sub}</p>}
      </div>
    </div>
  )
}
