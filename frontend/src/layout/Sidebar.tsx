import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import { cn } from '../lib/utils'
import { useAuth } from '../auth/AuthContext'
import { VERSAO_ATUAL } from '../app/changelog/data'
import { ChangelogModal } from '../app/changelog/ChangelogModal'
import logo from '../assets/logo.png'
import { gruposVisiveis } from './navegacao'

interface SidebarProps {
  collapsed: boolean
  /** No celular o menu é uma gaveta por cima da tela; no computador isto não muda nada. */
  mobileOpen?: boolean
  onMobileClose?: () => void
}

const FOCO = 'focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-action'

export function Sidebar({ collapsed, mobileOpen = false, onMobileClose = () => {} }: SidebarProps) {
  const { user } = useAuth()
  const [changelogAberto, setChangelogAberto] = useState(false)

  return (
    <>
      {mobileOpen && (
        <button
          type="button"
          aria-label="Fechar menu"
          onClick={onMobileClose}
          className="fixed inset-0 z-[35] cursor-default bg-overlay md:hidden"
        />
      )}

      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 flex-col overflow-hidden border-r border-borda bg-surface',
          'transition-[width] duration-300 ease-in-out md:visible md:static md:z-auto md:translate-x-0',
          collapsed ? 'md:w-[72px]' : 'md:w-64',
          // `invisible` tira os links da gaveta fechada do caminho do Tab.
          mobileOpen ? 'translate-x-0' : 'invisible -translate-x-full',
        )}
      >
        <div className={cn('flex h-16 shrink-0 items-center', collapsed ? 'justify-center' : 'px-5')}>
          {collapsed ? (
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-action-tint">
              <span className="text-sm font-bold text-action">G</span>
            </div>
          ) : (
            <img src={logo} alt="Health Safety" className="h-8 w-auto" />
          )}
        </div>

        <nav aria-label="Navegação principal" className="flex-1 space-y-4 overflow-y-auto overflow-x-hidden px-2 py-3">
          {gruposVisiveis(user).map((grupo) => (
            <div key={grupo.rotulo} role="group" aria-label={grupo.rotulo}>
              {collapsed ? (
                <div className="mx-auto mb-1 w-6 border-t border-borda" />
              ) : (
                <p aria-hidden="true" className="mb-1 px-3 text-[10px] font-semibold uppercase tracking-widest text-conteudo-muted">
                  {grupo.rotulo}
                </p>
              )}
              <div className="space-y-0.5">
                {grupo.itens.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === '/app'}
                    onClick={onMobileClose}
                    title={collapsed ? item.label : undefined}
                    aria-label={collapsed ? item.label : undefined}
                    className={({ isActive }) =>
                      cn(
                        'flex items-center rounded-lg text-sm font-medium transition-colors',
                        FOCO,
                        collapsed ? 'mx-1 justify-center py-2.5' : 'gap-3 border-l-2 py-2 pl-2.5 pr-3',
                        isActive
                          ? 'border-action bg-action-tint text-action hover:text-action'
                          : 'border-transparent text-conteudo-muted hover:bg-surface-elevated hover:text-conteudo-heading',
                      )
                    }
                  >
                    {item.icon}
                    {!collapsed && <span className="truncate">{item.label}</span>}
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="shrink-0 border-t border-borda p-2">
          <button
            type="button"
            onClick={() => setChangelogAberto(true)}
            title={collapsed ? `GestorHS v${VERSAO_ATUAL}` : 'Ver novidades'}
            className={cn(
              'w-full rounded-lg py-2 text-left transition-colors hover:bg-surface-elevated',
              FOCO,
              collapsed ? 'flex justify-center' : 'px-3',
            )}
          >
            {collapsed ? (
              <span className="text-xs font-semibold text-conteudo-muted">v{VERSAO_ATUAL}</span>
            ) : (
              <>
                <p className="text-xs font-semibold text-conteudo">GestorHS v{VERSAO_ATUAL}</p>
                <p className="mt-0.5 text-xs text-conteudo-muted">© 2026 Health &amp; Safety Tech</p>
              </>
            )}
          </button>
        </div>
      </aside>

      <ChangelogModal open={changelogAberto} onClose={() => setChangelogAberto(false)} />
    </>
  )
}
