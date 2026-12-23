import { type ReactNode, useEffect, useState } from 'react'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'

/** A partir do `md` do Tailwind o menu é fixo; abaixo disso é gaveta. */
function ehComputador(): boolean {
  return window.matchMedia?.('(min-width: 768px)').matches ?? true
}

export function MainLayout({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [dark, setDark] = useState(() => localStorage.getItem('gestorhs-theme') !== 'light')

  function toggleTheme() {
    const next = !dark
    setDark(next)
    localStorage.setItem('gestorhs-theme', next ? 'dark' : 'light')
    document.documentElement.classList.toggle('dark', next)
  }

  function alternarMenu() {
    if (ehComputador()) {
      setMobileOpen(false)
      setCollapsed((c) => !c)
    } else {
      setMobileOpen((o) => !o)
    }
  }

  useEffect(() => {
    if (!mobileOpen) return
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') setMobileOpen(false)
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [mobileOpen])

  return (
    <div className="flex h-screen overflow-hidden bg-surface-base">
      <Sidebar
        collapsed={collapsed && !mobileOpen}
        mobileOpen={mobileOpen}
        onMobileClose={() => setMobileOpen(false)}
      />
      <div className="flex flex-col flex-1 overflow-hidden min-w-0">
        <Topbar dark={dark} onToggleTheme={toggleTheme} onToggleSidebar={alternarMenu} />
        <main className="flex flex-col flex-1 overflow-y-auto">{children}</main>
      </div>
    </div>
  )
}
