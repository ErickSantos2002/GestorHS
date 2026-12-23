import { useEffect, useState, type FormEvent } from 'react'
import { Modal } from '../../components/ui/Modal'
import { Input } from '../../components/ui/Input'
import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { ApiError } from '../../lib/api'
import { comporResumo, manutencaoApi, type Manutencao, type ServicoManutencao } from './manutencao'
import { ordensApi } from './api'
import { hojeISO } from '../../lib/datas'

export function ManutencaoModal({ osId, onClose, onSalvo }: {
  osId: number
  onClose: () => void
  onSalvo: (m: Manutencao) => void
}) {
  // Catalogo INTEIRO (ativos e inativos). O filtro de exibicao acontece na
  // renderizacao, para nao perder de vista um servico ja escolhido que foi
  // desativado depois — ver `visiveis` abaixo.
  const [servicos, setServicos] = useState<ServicoManutencao[] | null>(null)
  const [escolhidos, setEscolhidos] = useState<number[]>([])
  const [numero, setNumero] = useState('')
  // Nasce com hoje: a manutencao e' registrada no dia em que foi feita, e a
  // data e' obrigatoria para gerar o relatorio.
  const [data, setData] = useState(hojeISO())
  const [resumo, setResumo] = useState('')
  // Guarda a ultima composicao automatica. Enquanto o texto for igual a ela, o
  // resumo acompanha a escolha de servicos; assim que o tecnico edita, para de
  // acompanhar — senao acrescentar um servico apagaria o texto dele.
  const [composicao, setComposicao] = useState('')
  // Modelo e serie entram no texto padrao. Vem de `certificadoCampos` porque e'
  // la que os overrides por OS ja estao aplicados — se o laboratorio corrigiu a
  // serie so naquela OS, o resumo usa a corrigida.
  const [aparelho, setAparelho] = useState<{ modelo: string | null; serie: string | null }>(
    { modelo: null, serie: null },
  )
  const [busca, setBusca] = useState('')
  const [erro, setErro] = useState('')
  // Falha REAL ao ler a manutencao ja registrada (500, rede fora) — diferente do
  // 404, que so quer dizer "ainda nao existe". Com o modal vazio por falha, um
  // PUT substituiria numero, data, servicos e o resumo revisado a mao; por isso
  // aqui salvar fica bloqueado ate recarregar.
  const [erroCarregar, setErroCarregar] = useState('')
  const [salvando, setSalvando] = useState(false)

  useEffect(() => {
    let vivo = true
    void manutencaoApi.listarServicos()
      .then((lista) => { if (vivo) setServicos(lista) })
      .catch(() => { if (vivo) setServicos([]) })
    // As duas chamadas juntas: a composicao na carga precisa do aparelho E dos
    // servicos salvos, e resolver em separado deixaria o texto ser montado com
    // "aparelho nao identificado" se `obter` chegasse primeiro.
    // `certificadoCampos` nunca rejeita aqui (o catch devolve o vazio) para que
    // a falta do aparelho nao esconda a manutencao ja registrada.
    void Promise.all([
      ordensApi.certificadoCampos(osId).catch(() => null),
      manutencaoApi.obter(osId).then((m) => ({ ok: true as const, m }))
        .catch((e: unknown) => ({ ok: false as const, e })),
    ]).then(([campos, res]) => {
      if (!vivo) return
      const modelo = campos?.modelo ?? null
      const serie = campos?.serie ?? null
      setAparelho({ modelo, serie })

      if (!res.ok) {
        // 404 = ainda nao ha manutencao, o caso normal da primeira vez.
        if (res.e instanceof ApiError && res.e.status === 404) return
        setErroCarregar('Não foi possível carregar a manutenção já registrada. '
          + 'Feche e abra de novo antes de salvar — salvar agora apagaria o que estiver gravado.')
        return
      }
      const m = res.m
      setNumero(m.numero ?? '')
      setData(m.data_manutencao ?? hojeISO())
      setResumo(m.resumo ?? '')
      // A composicao que ESTES servicos gerariam — nao o texto salvo. Se o
      // salvo bate com ela, foi automatico e segue acompanhando os servicos;
      // se difere, foi editado a mao e fica congelado.
      setComposicao(comporResumo(
        modelo, serie,
        m.servicos.map((s) => ({ codigo: s.codigo ?? null, descricao: s.descricao })),
      ))
      setEscolhidos(m.servicos.map((s) => s.servico))
    })
    return () => { vivo = false }
  }, [osId])

  function alternar(servico: ServicoManutencao) {
    const novos = escolhidos.includes(servico.id)
      ? escolhidos.filter((x) => x !== servico.id)
      : [...escolhidos, servico.id]
    setEscolhidos(novos)
    const escolhidosServicos = novos
      .map((id) => (servicos ?? []).find((s) => s.id === id))
      .filter((s): s is ServicoManutencao => s != null)
      .map((s) => ({ codigo: s.codigo, descricao: s.descricao }))
    const nova = comporResumo(aparelho.modelo, aparelho.serie, escolhidosServicos)
    if (resumo === composicao) {
      setResumo(nova)
    }
    setComposicao(nova)
  }

  // Inativo aparece SO se ja estiver escolhido nesta manutencao: escondê-lo
  // deixaria um serviço gravado sem checkbox — impossível de desmarcar, fora do
  // resumo composto e ainda assim impresso em "Tipo do Problema". Inativo que
  // ninguém escolheu continua fora, que é o ponto de desativar.
  // O Walbert passa os CODIGOS para o tecnico, nao os nomes — por isso a busca
  // casa codigo e descricao, e o codigo aparece ao lado de cada item.
  // Servico ja escolhido nunca some da lista, mesmo fora do filtro: sumir daria
  // a impressao de que a escolha se perdeu, e nao haveria como desmarcar.
  const termo = busca.trim().toLowerCase()
  const visiveis = (servicos ?? [])
    .filter((s) => s.ativo || escolhidos.includes(s.id))
    .filter((s) => !termo || escolhidos.includes(s.id)
      || (s.codigo ?? '').toLowerCase().includes(termo)
      || s.descricao.toLowerCase().includes(termo))

  const resumoDesacoplado = resumo !== composicao && resumo.trim() !== ''

  async function submeter(e: FormEvent) {
    e.preventDefault()
    if (erroCarregar) return
    // Numero e data sao exigidos aqui pelo mesmo motivo do 409 do backend: sem
    // eles o relatorio sai com "N°" e "Data da Manutenção" em branco.
    if (!numero.trim()) { setErro('Informe o número do relatório.'); return }
    if (!data) { setErro('Informe a data da manutenção.'); return }
    if (escolhidos.length === 0) { setErro('Escolha ao menos um serviço.'); return }
    setErro('')
    setSalvando(true)
    try {
      const m = await manutencaoApi.salvar(osId, {
        numero: numero.trim() || null,
        data_manutencao: data || null,
        resumo: resumo.trim() || null,
        servicos: escolhidos,
      })
      onSalvo(m)
      onClose()
    } catch (err) {
      setErro(err instanceof ApiError ? err.message : 'Falha ao salvar a manutenção')
    } finally {
      setSalvando(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title="Registrar manutenção"
      size="2xl"
      closeOnBackdrop={false}
      footer={
        <>
          <Button variant="secondary" type="button" onClick={onClose} disabled={salvando}>Cancelar</Button>
          <Button type="submit" form="form-manutencao" disabled={salvando || erroCarregar !== ''}>
            {salvando ? 'Salvando…' : 'Salvar manutenção'}
          </Button>
        </>
      }
    >
      <form id="form-manutencao" className="space-y-4" onSubmit={submeter}>
        {erroCarregar && (
          <div className="rounded-lg bg-tint-danger border border-danger/20 px-3 py-2.5 text-sm text-on-tint-danger">{erroCarregar}</div>
        )}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Input id="manut-numero" label="Número do relatório" value={numero}
                 onChange={(e) => setNumero(e.target.value)} maxLength={50} />
          <Input id="manut-data" label="Data da manutenção" type="date" value={data}
                 onChange={(e) => setData(e.target.value)} />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-3">
            <span className="block text-xs font-semibold text-conteudo-muted uppercase tracking-wide">Serviços executados</span>
            <Input
              id="manut-busca-servico"
              label=""
              aria-label="Buscar serviço"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
              placeholder="Buscar por código ou nome"
              className="max-w-56"
            />
          </div>
          {servicos === null ? (
            <Spinner className="w-5 h-5" />
          ) : visiveis.length === 0 ? (
            <p className="text-sm text-conteudo-muted">Nenhum serviço cadastrado — cadastre em Certificados › Serviços de manutenção.</p>
          ) : (
            <div className="space-y-1">
              {visiveis.map((s) => (
                <label key={s.id} className="flex items-center gap-2 text-sm text-conteudo">
                  <input type="checkbox" aria-label={s.descricao}
                         checked={escolhidos.includes(s.id)} onChange={() => alternar(s)} />
                  <span className="w-12 shrink-0 text-xs text-conteudo-muted tabular-nums">{s.codigo || '—'}</span>
                  {s.descricao}
                  {!s.ativo && (
                    <span className="text-xs text-on-tint-warning">(serviço desativado — desmarque para tirar do relatório)</span>
                  )}
                </label>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-1">
          <label htmlFor="manut-resumo" className="block text-xs font-semibold text-conteudo-muted uppercase tracking-wide">
            Resumo do serviço
          </label>
          <textarea id="manut-resumo" rows={6} value={resumo}
                    onChange={(e) => setResumo(e.target.value)}
                    className="w-full rounded-lg bg-surface border border-borda-strong px-3 py-2 text-sm text-conteudo focus:outline-none focus-visible:ring-2 focus-visible:ring-action" />
          {resumoDesacoplado && (
            <p className="text-xs text-conteudo-muted">
              Você editou este texto — ele não acompanha mais os serviços escolhidos.
            </p>
          )}
        </div>

        {erro && <div className="rounded-lg bg-tint-danger border border-danger/20 px-3 py-2.5 text-sm text-on-tint-danger">{erro}</div>}
      </form>
    </Modal>
  )
}
