import { useState } from 'react'
import { cn } from '../../lib/utils'
import { ModelosTab } from './ModelosTab'
import { ImagensTab } from './ImagensTab'
import { AvulsosTab } from './AvulsosTab'
import { CertificadosGeraisTab } from './CertificadosGeraisTab'
import { ConfiguracoesTab } from './ConfiguracoesTab'
import { EmitidosTab } from './EmitidosTab'
import { ServicosManutencaoTab } from './ServicosManutencaoTab'
import { PageContainer } from '../../components/ui/Page'

const ABAS = ['Modelos', 'Imagens', 'Em branco', 'Gerais', 'Emitidos', 'Configurações', 'Serviços de manutenção'] as const
type Aba = (typeof ABAS)[number]

export function CertificadosPage() {
  const [aba, setAba] = useState<Aba>('Modelos')
  return (
    <PageContainer>
      <div>
        <h1 className="text-2xl font-extrabold text-conteudo-heading">Certificados</h1>
        <p className="text-sm text-conteudo-muted mt-0.5">Modelos de certificado por aparelho, biblioteca de imagens, certificados em branco e a relação dos certificados já emitidos.</p>
      </div>
      <div className="flex flex-wrap gap-2">
        {ABAS.map((a) => (
          <button key={a} onClick={() => setAba(a)}
            className={cn('text-xs px-3 py-1.5 rounded-full font-medium transition-all',
              aba === a ? 'bg-action-tint text-action' : 'text-conteudo-muted hover:text-conteudo hover:bg-surface-elevated')}>
            {a}
          </button>
        ))}
      </div>
      {aba === 'Modelos' ? <ModelosTab />
        : aba === 'Imagens' ? <ImagensTab />
        : aba === 'Em branco' ? <AvulsosTab />
        : aba === 'Gerais' ? <CertificadosGeraisTab />
        : aba === 'Emitidos' ? <EmitidosTab />
        : aba === 'Configurações' ? <ConfiguracoesTab />
        : <ServicosManutencaoTab />}
    </PageContainer>
  )
}
