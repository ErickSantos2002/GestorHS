import { type InputHTMLAttributes } from 'react'
import { cn } from '../../lib/utils'

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string
}

export function Input({ label, id, className, ...props }: InputProps) {
  return (
    <div>
      {label && (
        <label htmlFor={id} className="block text-sm font-medium text-conteudo mb-1.5">
          {label}
        </label>
      )}
      <input
        id={id}
        className={cn(
          'w-full px-3 py-2.5 text-sm rounded-lg border border-borda-strong bg-surface',
          'text-conteudo-heading placeholder:text-conteudo-muted',
          'focus:outline-none focus-visible:ring-2 focus-visible:ring-action focus:border-transparent transition-colors',
          className,
        )}
        {...props}
      />
    </div>
  )
}
