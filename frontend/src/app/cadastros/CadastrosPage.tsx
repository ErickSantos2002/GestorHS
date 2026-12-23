import { useState } from 'react'
import { cn } from '../../lib/utils'
import { useAuth } from '../../auth/AuthContext'
import { isAdmin } from '../../auth/roles'
import { CadastroSimples } from './CadastroSimples'
import { GruposPanel } from './GruposPanel'
import { CategoriasPanel } from './CategoriasPanel'
import { EquipamentosPanel } from './EquipamentosPanel'
import { FasesPanel } from './FasesPanel'
import { setoresApi, marcasApi, funcoesApi, type Setor, type Marca, type Funcao } from './api'
import { PageContainer } from '../../components/ui/Page'

const ABAS = ['Setores', 'Marcas', 'Grupos', 'Categorias', 'Equipamentos', 'Funções', 'Fases'] as const
type Aba = (typeof ABAS)[number]

export function CadastrosPage() {
  const { user } = useAuth()
  const [aba, setAba] = useState<Aba>('Setores')

  if (!isAdmin(user)) {
    return (
      <div className="px-4 md:px-6 py-6">
        <p className="text-sm text-conteudo-muted">Acesso restrito a administradores.</p>
      </div>
    )
  }

  return (
    <PageContainer>
      <h1 className="text-2xl font-extrabold text-conteudo-heading">Cadastros</h1>
      <div className="flex flex-wrap gap-2">
        {ABAS.map((a) => (
          <button
            key={a}
            onClick={() => setAba(a)}
            className={cn(
              'text-xs px-3 py-1.5 rounded-full font-medium transition-all',
              aba === a ? 'bg-action-tint text-action' : 'text-conteudo-muted hover:text-conteudo hover:bg-surface-elevated',
            )}
          >
            {a}
          </button>
        ))}
      </div>
      <div className="rounded-xl bg-surface border border-borda p-5">
        {aba === 'Setores' && <CadastroSimples<Setor> titulo="Setores" rotuloNovo="Novo setor" client={setoresApi} />}
        {aba === 'Marcas' && <CadastroSimples<Marca> titulo="Marcas" rotuloNovo="Nova marca" client={marcasApi} />}
        {aba === 'Grupos' && <GruposPanel />}
        {aba === 'Categorias' && <CategoriasPanel />}
        {aba === 'Equipamentos' && <EquipamentosPanel />}
        {aba === 'Funções' && <CadastroSimples<Funcao> titulo="Funções" rotuloNovo="Nova função" client={funcoesApi} />}
        {aba === 'Fases' && <FasesPanel />}
      </div>
    </PageContainer>
  )
}
