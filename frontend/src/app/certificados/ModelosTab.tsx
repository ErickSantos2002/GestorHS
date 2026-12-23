import { useEffect, useState } from 'react'
import { certificadosApi, CAMPOS_CERTIFICADO, type ModeloItem } from './api'
import { Spinner } from '../../components/ui/Spinner'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { SearchBar } from '../../components/ui/SearchBar'
import { Pagination } from '../../components/ui/Pagination'
import { usePaginacaoLocal } from '../../lib/usePaginacaoLocal'
import { Badge } from '../../components/ui/Badge'
import { useAuth } from '../../auth/AuthContext'
import { isAdmin } from '../../auth/roles'
import { ApiError } from '../../lib/api'

export function ModelosTab() {
  const { user } = useAuth()
  const podeEditar = isAdmin(user) || user?.funcao === 'Laboratório'
  const [q, setQ] = useState('')
  const [busca, setBusca] = useState('')
  const [itens, setItens] = useState<ModeloItem[] | null>(null)
  const [selecionado, setSelecionado] = useState<ModeloItem | null>(null)
  const [generico, setGenerico] = useState(false)
  const [texto, setTexto] = useState('')
  const [descricao, setDescricao] = useState('')
  const [carregandoEd, setCarregandoEd] = useState(false)
  const [salvando, setSalvando] = useState(false)
  const [erro, setErro] = useState('')
  const { page, setPage, totalPages, total, pageSize, visiveis } = usePaginacaoLocal(itens, 15)

  useEffect(() => {
    let vivo = true
    certificadosApi.listarModelos({ q: busca || undefined })
      .then((r) => { if (vivo) setItens(r.items) })
      .catch(() => { if (vivo) setItens([]) })
    return () => { vivo = false }
  }, [busca])

  function carregar(equip: number, t: 'C' | 'M') {
    setCarregandoEd(true); setErro('')
    certificadosApi.obterModelo(equip, t)
      .then((c) => { setTexto(c.texto); setDescricao(c.descricao ?? '') })
      .catch(() => setErro('Falha ao carregar o certificado'))
      .finally(() => setCarregandoEd(false))
  }

  function abrir(m: ModeloItem) { setGenerico(false); setSelecionado(m); carregar(m.equipamento, 'C') }

  function abrirGenerico() {
    setSelecionado(null); setGenerico(true)
    setCarregandoEd(true); setErro('')
    certificadosApi.obterModeloGenerico('M')
      .then((c) => { setTexto(c.texto); setDescricao(c.descricao ?? '') })
      .catch((e) => {
        // ainda sem modelo cadastrado — comeca vazio, nao e erro
        if (e instanceof ApiError && e.status === 404) { setTexto(''); setDescricao('') }
        else setErro('Falha ao carregar o certificado')
      })
      .finally(() => setCarregandoEd(false))
  }

  function fechar() { setSelecionado(null); setGenerico(false) }

  async function salvar() {
    if (!selecionado && !generico) return
    setSalvando(true); setErro('')
    try {
      if (generico) {
        await certificadosApi.salvarModeloGenerico({ descricao: descricao.trim() || null, texto }, 'M')
      } else if (selecionado) {
        // Modelo por aparelho e' sempre de CALIBRACAO. Manutencao tem um modelo
        // unico para todos, editado pelo cartao "Relatório de Manutenção" — e um
        // modelo de manutencao por aparelho venceria o generico em silencio
        // (ver `modelo_para`), fazendo aquele aparelho parar de acompanhar as
        // revisoes da Qualidade sem ninguem perceber.
        await certificadosApi.salvarModelo(selecionado.equipamento, { descricao: descricao.trim() || null, texto }, 'C')
        setItens((cur) => cur?.map((m) => m.equipamento === selecionado.equipamento
          ? { ...m, tem_calibracao: true } : m) ?? null)
      }
    } catch (e) {
      setErro(e instanceof ApiError ? e.message : 'Falha ao salvar')
    } finally { setSalvando(false) }
  }

  if (selecionado || generico) {
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <button onClick={fechar} className="text-xs text-conteudo-link hover:underline">← Modelos</button>
            <h2 className="text-lg font-bold text-conteudo-heading">{generico ? 'Relatório de Manutenção' : selecionado?.equipamento_descricao}</h2>
          </div>
          <div className="flex items-center gap-3">
            {podeEditar && <Button onClick={salvar} disabled={salvando || carregandoEd}>{salvando ? 'Salvando…' : 'Salvar'}</Button>}
          </div>
        </div>
        {erro && <p className="text-sm text-on-tint-danger">{erro}</p>}
        <div className="flex flex-wrap gap-1.5">
          {CAMPOS_CERTIFICADO.map((c) => (
            <span key={c.campo} title={c.desc} className="rounded-full bg-surface-elevated border border-borda px-2 py-0.5 text-xs text-conteudo-muted font-mono">{c.campo}</span>
          ))}
        </div>
        {carregandoEd ? <div className="py-10 flex justify-center"><Spinner className="w-7 h-7" /></div> : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="space-y-2">
              <Input id="cert-desc" label="Descrição (opcional)" value={descricao} onChange={(e) => setDescricao(e.target.value)} />
              <label className="block text-xs font-semibold text-conteudo-muted uppercase tracking-wide">Código-fonte (HTML)</label>
              <textarea value={texto} onChange={(e) => setTexto(e.target.value)} readOnly={!podeEditar}
                className="w-full h-[60vh] px-3 py-2 text-xs font-mono rounded-lg border border-borda-strong bg-surface text-conteudo focus:outline-none focus-visible:ring-2 focus-visible:ring-action" />
            </div>
            <div className="space-y-2">
              <label className="block text-xs font-semibold text-conteudo-muted uppercase tracking-wide">Pré-visualização</label>
              <iframe title="preview" sandbox="" srcDoc={texto} className="w-full h-[60vh] rounded-lg border border-borda bg-white" />
            </div>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <SearchBar
        id="busca-modelo"
        value={q}
        onChange={setQ}
        onSubmit={(e) => { e.preventDefault(); setPage(1); setBusca(q.trim()) }}
        placeholder="Buscar modelo — ex.: Mark X"
      />
      {/* O relatório de manutenção é um só para todos os aparelhos: os
          relatórios só diferem em marca, modelo e série, que são dados. */}
      <div className="rounded-lg border border-borda px-3 py-2.5 flex items-center justify-between">
        <div>
          <p className="text-sm text-conteudo">Relatório de Manutenção</p>
          <p className="text-xs text-conteudo-muted">Modelo único, usado por todos os aparelhos</p>
        </div>
        <Button variant="secondary" onClick={() => abrirGenerico()}>Editar código-fonte</Button>
      </div>
      {itens === null ? <div className="py-10 flex justify-center"><Spinner className="w-7 h-7" /></div> : (
        <div className="rounded-xl border border-borda divide-y divide-borda overflow-hidden">
          {visiveis.map((m) => (
            <button key={m.equipamento} onClick={() => abrir(m)}
              className="w-full flex items-center justify-between gap-3 px-4 py-3 text-left hover:bg-surface-elevated transition-colors">
              <span className="text-sm text-conteudo">{m.equipamento_descricao ?? `#${m.equipamento}`}</span>
              {m.tem_calibracao || m.tem_manutencao ? (
                <span className="flex gap-1.5">
                  {m.tem_calibracao && <Badge tone="primary">Calibração</Badge>}
                  {m.tem_manutencao && <Badge tone="info">Manutenção</Badge>}
                </span>
              ) : <Badge tone="neutral">Sem certificado</Badge>}
            </button>
          ))}
          {itens.length === 0 && <p className="px-4 py-8 text-center text-sm text-conteudo-muted">Nenhum modelo.</p>}
        </div>
      )}
      {itens && total > 0 && (
        <Pagination page={page} totalPages={totalPages} total={total} pageSize={pageSize} onPageChange={setPage} itemLabel="modelos" />
      )}
    </div>
  )
}
