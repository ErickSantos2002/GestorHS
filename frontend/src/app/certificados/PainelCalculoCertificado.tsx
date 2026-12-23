import type { CalculoPrevia, CertificadoPadrao } from './api'

const secao = 'text-xs font-semibold text-conteudo-muted uppercase tracking-wide'

/** Bloco somente-leitura do calculo do EPS-LAB-002: erros por medicao, incerteza
 *  expandida, aviso de fora-da-faixa e a linha do cilindro que sera gravado.
 *
 *  Compartilhado entre `CamposCertificado` (OS e venda) e `CertificadoAvulsoModal`
 *  para nao duplicar essa apresentacao — os dois consomem `useCalculoCertificado`
 *  e passam o resultado aqui. Nenhum dos dois blocos bloqueia a geracao do
 *  certificado: um aparelho reprovado ou sem cilindro cadastrado tambem precisa
 *  sair com o documento.
 */
export function PainelCalculoCertificado({ previa, padroes, padrao }: {
  previa: CalculoPrevia | null
  padroes: CertificadoPadrao[] | null
  padrao: CertificadoPadrao | null
}) {
  return (
    <>
      {padroes !== null && (
        <p className="text-xs text-conteudo-muted">
          {padrao ? (
            <>
              Cilindro que será gravado: <strong className="text-conteudo">{padrao.numero_cilindro}</strong>
              {' '}· certificado {padrao.numero_certificado ?? '—'}
              {' '}· {padrao.concentracao ?? '—'} {padrao.unidade ?? ''}
            </>
          ) : (
            <span className="text-on-tint-warning">
              Nenhum cilindro cadastrado cobre esta data — a seção de padrões sairá em branco.
            </span>
          )}
        </p>
      )}
      {previa && (
        <div className="rounded-lg border border-borda bg-surface-elevated p-3 space-y-2">
          <p className={secao}>Cálculo (somente leitura)</p>
          {previa.fora_da_faixa.some(Boolean) && (
            <p className="text-xs text-on-tint-danger">
              Medição fora da faixa {previa.limite_minimo} – {previa.limite_maximo}. Confira antes de gerar.
            </p>
          )}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs text-conteudo-muted">
            {previa.erros.map((erro, i) => (
              <span key={i}>Erro {i + 1}: <strong className="text-conteudo">{erro || '—'}</strong></span>
            ))}
          </div>
          <p className="text-xs text-conteudo-muted">
            Incerteza expandida (U): <strong className="text-conteudo">{previa.incerteza_expandida}</strong>
            {' '}· k = {previa.fator_k} (95% de confiança)
          </p>
        </div>
      )}
    </>
  )
}
