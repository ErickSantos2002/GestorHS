import { type ReactNode } from 'react'
import { IconX } from './icons'

interface DrawerProps {
  open: boolean
  onClose: () => void
  title: string
  children: ReactNode
}

export function Drawer({ open, onClose, title, children }: DrawerProps) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex">
      <div className="flex-1 bg-overlay" onClick={onClose} />
      <div className="w-[380px] bg-surface border-l border-borda flex flex-col h-full shadow-xl">
        <div className="flex items-center justify-between px-5 py-4 border-b border-borda shrink-0">
          <h2 className="text-sm font-semibold text-conteudo">{title}</h2>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-conteudo-muted hover:text-conteudo hover:bg-surface-elevated transition-colors"
            aria-label="Fechar"
          >
            <IconX className="w-4 h-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5 space-y-4">{children}</div>
      </div>
    </div>
  )
}
