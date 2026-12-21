# Certificados e relatório de manutenção

> Detalhe movido do CLAUDE.md da raiz (dez/2026). Regras curtas e críticas ficam lá; aqui o porquê e o histórico.

### Certificados (área mais ativa do código)
A geração de certificado é o subsistema mais elaborado:
- [backend/app/core/certificado_gerar.py](../../backend/app/core/certificado_gerar.py) — motor que monta o contexto a partir da OS e substitui tokens `[campo]` no HTML do modelo. A lista `CAMPOS` define os tokens suportados (nomes batem com o legado, com aliases amigáveis).
- **Overrides por OS**: a coluna `ordens.cert_overrides` (JSON, migração `0008`) guarda ajustes de campos válidos só para aquela OS. `montar_contexto` sobrepõe esses overrides sem alterar o cadastro do cliente/aparelho. O endpoint `certificado-campos` ([certificados_os.py](../../backend/app/api/certificados_os.py)) entrega os campos pré-preenchidos e editáveis; o modal do frontend grava os overrides ao gerar/regerar.
- Certificado pode ser gerado em **qualquer OS pós-laboratório (fases 5–8)**, inclusive sob demanda em OS antigas.
- [certificado_pdf.py](../../backend/app/core/certificado_pdf.py) gera o PDF; [storage.py](../../backend/app/core/storage.py) lida com upload de imagens/PDF (limite 10 MB; `UPLOAD_DIR` em config).

⚠️ **O token `[modelo]` vem de `equipamentos.descricao`** (`modelo_marca()`), mas **os modelos de certificado de calibração trazem o modelo FIXO no HTML** — nenhum deles usa o token. Só o modelo único de **manutenção** usa `[modelo]`, então renomear um equipamento do catálogo muda o relatório de manutenção e **não** o certificado de calibração. Foi o que permitiu unificar em set/2026 os cadastros duplicados de **Mark-X** (ids 3 + 1) e **Mercury** (ids 4 + 29) — duplicados só pela impressora, distinção que o certificado não faz. Sobraram os ids **3 (`Mark-X`)** e **4 (`Mercury`)**; `unificar_markx_mercury` fez a migração e recusa o par se os modelos divergirem.

⚠️ **Quatro FKs referenciam `equipamentos.id`**: `equipamentos_cliente`, `certificados` e as **legadas `documentos` e `links`** (sem model aqui — nada no GestorHS as lê, mas a FK existe). Apagar um cadastro sem tratar as quatro morre em `documentos_equipamento_fkey`. Levante FK sempre por **`pg_constraint`**: uma consulta ao `information_schema` juntando `constraint_column_usage` devolve vazio e dá a falsa impressão de que não há FK nenhuma.

`status_calibracao()` em [calibracao.py](../../backend/app/core/calibracao.py) classifica a próxima calibração (`sem_data`/`vencido`/`vencendo`/`em_dia`, janela padrão 90 dias) — reutilize-o em vez de recalcular.

### Relatório de Manutenção
Documento irmão do certificado de calibração, gerado pelo **mesmo motor** (modelo HTML no banco com tokens `[campo]` + Playwright). O que muda:

- **Modelo ÚNICO para todos os aparelhos** — os relatórios só diferem em marca, modelo e série, que são dados. Vive em `certificados` com `equipamento` **nulo**, e `modelo_para()` cai nele quando não há modelo do aparelho. ⚠️ **Esse fallback vale só para o tipo `M`**: existe um registro tipo `C` com `equipamento` nulo (o "legado" de julho) que não pode virar padrão de calibração. As rotas por aparelho recusam `tipo=M`.
- **A fonte do modelo é versionada** em `docs/certificado-manutencao/modelo-relatorio-manutencao.html`. Editar lá e publicar com `python -m app.scripts.publicar_modelo_manutencao --aplicar` (mostra o diff antes) — colar à mão na tela fazia as duas versões divergirem em silêncio.
- **O registro da manutenção** fica em `manutencoes` (uma por OS, espelhando a unicidade de `os_certificados`), com N serviços de um **catálogo fechado** (`manutencao_servicos`, com `codigo` que amarra ao catálogo comercial `servicos`). Núcleo puro em [app/core/manutencao.py](../../backend/app/core/manutencao.py).
- **O resumo é composto**, não digitado: aparelho e frase de conformidade uma vez, serviços listados. A composição tem dono no **servidor** (`compor_resumo`); o modal só faz preview, com um espelho em `frontend/src/app/ordens/manutencao.ts` — mexer num, mexer no outro.
- **O resumo editado à mão fica congelado.** O modal guarda a última composição automática e só recompõe enquanto o texto for igual a ela. Ao reabrir, `composicao` é **recalculada a partir dos serviços salvos**, nunca copiada do texto salvo — copiar fazia o texto do técnico ser sobrescrito ao marcar qualquer serviço.
- Gerar sem manutenção registrada é recusado com 409: documento em branco não deve sair.
