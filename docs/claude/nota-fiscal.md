# Nota fiscal por caixa

> Detalhe movido do CLAUDE.md da raiz (dez/2026). Regras curtas e críticas ficam lá; aqui o porquê e o histórico.

### Nota fiscal: N por CAIXA, colunas antigas congeladas
A nota fiscal foi de **uma por OS** (três colunas em `ordens`) para **N por CAIXA** (tabela `notas_fiscais`, migração `0029`) em set/2026 — o Financeiro precisa anexar, além da nota do serviço, a de remessa do envio.

- **Anexar é em lote e ACUMULA.** `POST /caixas/{id}/notas-fiscais` recebe três **listas paralelas** (`numeros`, `arquivos_pdf`, `arquivos_xml`) e grava tudo-ou-nada: se um arquivo do lote for inválido, os já gravados são apagados do disco antes do erro subir. O comportamento antigo *substituía* a nota anterior; o novo acrescenta.
- **Anexar e remover valem nas fases 10 e 7** (`FASES_NOTA` em [notas_fiscais.py](../../backend/app/api/notas_fiscais.py)) — é a janela em que o Financeiro ainda corrige a nota errada. Lista explícita, nunca `fase >= 7`.
- ⚠️ **As colunas `ordens.nota_fiscal`, `nota_fiscal_xml` e `nota_fiscal_numero` estão CONGELADAS**: existem, mas nenhum caminho novo escreve nelas. Servem só para manter de pé `GET /ordens/{id}/nota-fiscal` e o link público `nf:{ordem_id}`, cujos links já estão publicados em cards do TaskHS. **Não volte a escrever nelas** — dual-write criaria duas fontes de verdade para o mesmo dado.
- **O subdir depende da origem da nota.** `nota_fiscal.subdir_nota(ordem_id, caixa_id)`: nota criada pela tela vive em `notas-fiscais/caixa/{caixa_id}`; nota vinda do backfill tem `ordem` preenchido e aponta para `notas-fiscais/{ordem_id}`, onde o arquivo já estava. A `0029` **não move arquivo nenhum**.
- ⚠️ **`NotaFiscal.ordem` e `Ordem.notas_fiscais` são nomes simétricos com sentidos OPOSTOS**: o primeiro é "os arquivos desta nota ficaram no subdir daquela OS" (marca do backfill); o segundo é "as notas da minha caixa".
- **O guard de avanço aceita DUAS fontes** (`_tem_nota_fiscal` em [caixas.py](../../backend/app/api/caixas.py)): linha em `notas_fiscais` **ou** coluna legada em alguma OS ativa. O segundo termo existe para caixa antiga com PDF sem XML, que ficou fora do backfill (`arquivo_xml` é NOT NULL). A semântica é **"alguma OS tem nota"**, não "todas" — mudou em set/2026 e tem teste próprio.
- **Link público por nota** é `nf:n:{nota_id}` ([nota_fiscal_link.py](../../backend/app/core/nota_fiscal_link.py)), com prefixo próprio para não colidir com o `nf:{ordem_id}`, que **não pode mudar**. PDF e XML assinam mensagens distintas.
- **A obs4 do card do TaskHS** tem uma linha por nota (`NF <numero> — PDF: ... · XML: ...`) e cai no formato legado quando a caixa não tem linha na tabela. O único teste que percorre a corrente inteira (HTTP → `agendar_espelhamento_caixa` → `_montar_payload_caixa` → obs4) é `test_anexar_nota_fiscal_reagenda_card`; os demais chamam `montar_obs_caixa` direto e **não pegariam** um `notas=notas` esquecido na chamada.
