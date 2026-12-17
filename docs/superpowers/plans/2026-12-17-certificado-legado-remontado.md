# Certificado legado remontado Implementation Plan

> Execução: nativa. **Spec:** docs/superpowers/specs/2026-12-17-certificado-legado-remontado-design.md

### Task 1: `app/core/certificado_legado_layout.py` (puro) + `tests/test_certificado_legado_layout.py`
- `extrair(html: str) -> DadosLegado | None` — HTMLParser em blocos (parágrafo com quebras,
  tabela como linhas de células); campos do cabeçalho por regex; seções pelos títulos
  CONDIÇÕES AMBIENTAIS / PROCEDIMENTO DE CALIBRAÇÃO / PADRÃO UTILIZADO / RESULTADOS OBTIDOS /
  NOTAS; "Data da emissão" e signatário no fim. `None` sem cliente, série ou resultados.
- `montar(d: DadosLegado, assinatura_src: str = "") -> str` — HTML completo, todo texto escapado.
- `renderizar(html: str) -> str` em `certificado_legado.py`: `montar(extrair())` ou fallback
  `preparar_html`.
- Fixtures anonimizadas das duas variações; teste de fallback; teste de escape.
- Validação: rodar `extrair` nos 10.307 HTMLs de produção (somente leitura) e medir a taxa.

### Task 2: rota pública usa `renderizar`; changelog v1.77.0.
