import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import { IconMenu, IconMoon, IconLogout, IconUser } from '../components/ui/icons'
import { Toggle } from '../components/ui/Toggle'

function iniciais(nome: string | null, email: string): string {
  const base = (nome ?? email).trim()
  const partes = base.split(/\s+/)
  if (partes.length >= 2) return (partes[0][0] + partes[1][0]).toUpperCase()
  return base.slice(0, 2).toUpperCase()
}

interface TopbarProps {
  dark: boolean
  onToggleTheme: () => void
  onToggleSidebar: () => void
}

const FOCO = 'focus:outline-none focus-visible:ring-2 focus-visible:ring-action'
const ITEM_MENU = 'flex w-full items-center gap-2.5 px-3 py-2.5 text-left text-sm transition-colors'

export function Topbar({ dark, onToggleTheme, onToggleSidebar }: TopbarProps) {
  const { user, logout } = useAuth()
  const [aberto, setAberto] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setAberto(false)
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') setAberto(false)
    }
    document.addEventListener('mousedown', onDoc)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDoc)
      document.removeEventListener('keydown', onKey)
    }
  }, [])

  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b border-borda bg-surface px-4 md:px-6">
      <button
        type="button"
        onClick={onToggleSidebar}
        aria-label="Alternar menu"
        className={`rounded-lg p-2 text-conteudo-muted transition-colors hover:bg-surface-elevated hover:text-conteudo-heading ${FOCO}`}
      >
        <IconMenu />
      </button>

      <div className="relative" ref={ref}>
        <button
          type="button"
          onClick={() => setAberto((o) => !o)}
          aria-label="Menu do usuário"
          aria-expanded={aberto}
          className={`flex items-center gap-3 rounded-lg p-1.5 text-left transition-colors hover:bg-surface-elevated ${FOCO}`}
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-action text-xs font-bold text-on-primary">
            {user ? iniciais(user.nome, user.email) : '?'}
          </span>
          {user && (
            <span className="hidden md:block">
              <span className="block text-sm font-medium leading-tight text-conteudo-heading">{user.nome || user.email}</span>
              {user.funcao && (
                <span data-testid="usuario-funcao" className="block text-xs leading-tight text-conteudo-muted">{user.funcao}</span>
              )}
            </span>
          )}
        </button>

        {aberto && (
          <div className="absolute right-0 top-full z-50 mt-2 w-60 overflow-hidden rounded-xl border border-borda bg-surface shadow-xl">
            {user && (
              <div className="border-b border-borda px-3 py-2.5">
                {user.nome && <p className="truncate text-sm font-medium text-conteudo-heading">{user.nome}</p>}
                <p className="truncate text-xs text-conteudo-muted">{user.email}</p>
              </div>
            )}
            <Link
              to="/app/conta"
              onClick={() => setAberto(false)}
              className={`${ITEM_MENU} text-conteudo hover:bg-surface-elevated`}
            >
              <IconUser className="w-4 h-4" />
              Minha conta
            </Link>
            <div className={`${ITEM_MENU} text-conteudo`}>
              <IconMoon className="w-4 h-4" />
              <span aria-hidden="true" className="flex-1">Modo escuro</span>
              <Toggle checked={dark} onChange={onToggleTheme} label="Modo escuro" />
            </div>
            <button
              type="button"
              onClick={() => {
                setAberto(false)
                logout()
              }}
              className={`${ITEM_MENU} border-t border-borda text-on-tint-danger hover:bg-tint-danger`}
            >
              <IconLogout className="w-4 h-4" />
              Sair
            </button>
          </div>
        )}
      </div>
    </header>
  )
}
