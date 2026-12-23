import { type SelectHTMLAttributes } from 'react'
import { cn } from '../../lib/utils'
import { IconChevronDown } from './icons'

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label?: string
}

export function Select({ label, id, className, children, ...props }: SelectProps) {
  return (
    <div>
      {label && (
        <label htmlFor={id} className="block text-sm font-medium text-conteudo mb-1.5">
          {label}
        </label>
      )}
      <div className="relative">
        <select
          id={id}
          className={cn(
            'appearance-none w-full pl-3 pr-8 py-2 text-sm rounded-lg border border-borda-strong bg-surface',
            'text-conteudo focus:outline-none focus-visible:ring-2 focus-visible:ring-action cursor-pointer transition-colors',
            className,
          )}
          {...props}
        >
          {children}
        </select>
        <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-conteudo-muted pointer-events-none">
          <IconChevronDown className="w-4 h-4" />
        </span>
      </div>
    </div>
  )
}
