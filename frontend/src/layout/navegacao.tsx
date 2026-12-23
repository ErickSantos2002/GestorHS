import type { ReactNode } from 'react'
import type { User } from '../auth/AuthContext'
import { isAdmin, isConsulta, podeGerenciarPropostas, podeVerProdutos, podeVerPropostas } from '../auth/roles'
import { IconDashboard, IconUsers, IconCadastros, IconClientes, IconEmpresas, IconFrota, IconOrdens, IconCobranca, IconSolicitacoes, IconCaixas, IconCertificado, IconNote, IconWrench, IconTag } from '../components/ui/icons'

export interface NavItem {
  label: string
  icon: ReactNode
  to: string
  adminOnly?: boolean
  visivel?: (user: User | null) => boolean
}

export interface GrupoNav {
  rotulo: string
  itens: NavItem[]
}

const GRUPOS: GrupoNav[] = [
  {
    rotulo: 'Operação',
    itens: [
      { label: 'Dashboard', icon: <IconDashboard />, to: '/app' },
      { label: 'Caixas', icon: <IconCaixas />, to: '/app/caixas' },
      { label: 'Ordens', icon: <IconOrdens />, to: '/app/ordens' },
      { label: 'Certificados', icon: <IconCertificado />, to: '/app/certificados' },
    ],
  },
  {
    rotulo: 'Clientes',
    itens: [
      { label: 'Clientes', icon: <IconClientes />, to: '/app/clientes' },
      { label: 'Empresas', icon: <IconEmpresas />, to: '/app/empresas' },
      { label: 'Equipamentos', icon: <IconFrota />, to: '/app/equipamentos' },
      { label: 'Cobrança', icon: <IconCobranca />, to: '/app/cobranca' },
    ],
  },
  {
    rotulo: 'Comercial',
    itens: [
      { label: 'Propostas', icon: <IconNote />, to: '/app/propostas', visivel: podeVerPropostas },
      { label: 'Serviços', icon: <IconWrench />, to: '/app/catalogo/servicos', visivel: podeGerenciarPropostas },
      { label: 'Produtos', icon: <IconTag />, to: '/app/catalogo/produtos', visivel: podeVerProdutos },
    ],
  },
  {
    rotulo: 'Administração',
    itens: [
      { label: 'Usuários', icon: <IconUsers />, to: '/app/usuarios', adminOnly: true },
      { label: 'Cadastros', icon: <IconCadastros />, to: '/app/cadastros', adminOnly: true },
      { label: 'Logs de Integração', icon: <IconSolicitacoes />, to: '/app/integracao', adminOnly: true },
    ],
  },
]

// A função Consulta vê só o que serve para pesquisar a base; o resto do menu some.
const ITENS_CONSULTA = new Set(['/app', '/app/clientes', '/app/empresas', '/app/equipamentos', '/app/catalogo/produtos'])

function itemVisivel(item: NavItem, user: User | null): boolean {
  if (isConsulta(user)) return ITENS_CONSULTA.has(item.to)
  return (!item.adminOnly || isAdmin(user)) && (!item.visivel || item.visivel(user))
}

/** Os grupos do menu para este usuário. Grupo sem nenhum item visível não aparece. */
export function gruposVisiveis(user: User | null): GrupoNav[] {
  return GRUPOS.map((g) => ({ ...g, itens: g.itens.filter((i) => itemVisivel(i, user)) })).filter(
    (g) => g.itens.length > 0,
  )
}
