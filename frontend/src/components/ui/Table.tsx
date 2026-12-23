import { type ReactNode } from 'react'

interface TableProps {
  head: ReactNode
  children: ReactNode
  /** Rodapé dentro do card da tabela (ex.: paginação), separado por uma linha fina. */
  footer?: ReactNode
}

export function Table({ head, children, footer }: TableProps) {
  return (
    <div className="rounded-xl border border-borda bg-surface overflow-hidden">
      {/* O card corta no canto arredondado; quem rola na tela estreita e' este miolo. */}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-borda bg-surface-elevated">{head}</tr>
          </thead>
          <tbody className="divide-y divide-borda">{children}</tbody>
        </table>
      </div>
      {footer && <div className="border-t border-borda px-5 py-3">{footer}</div>}
    </div>
  )
}

export function TH({ children }: { children: ReactNode }) {
  return <th className="text-left px-5 py-3 text-xs font-semibold uppercase tracking-wider text-conteudo-muted">{children}</th>
}

export function TD({ children }: { children: ReactNode }) {
  return <td className="px-5 py-4">{children}</td>
}
