# Consulta pública de certificados — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** página pública `/consulta` (CNPJ → frota, série → aparelho, com certificados para baixar) e remoção do portal e do módulo Solicitações.

**Architecture:** núcleo puro em `backend/app/core/consulta_publica.py` (validação, montagem dos certificados), I/O em `backend/app/api/consulta_publica.py`, links assinados novos em `backend/app/core/` no padrão de `certificado_geral_link.py`, limite por IP em memória em `backend/app/core/limite_ip.py`. Frontend em `frontend/src/consulta/`, rota pública fora de `/app`.

**Tech Stack:** FastAPI · SQLAlchemy 2 · pytest (SQLite in-memory) · React 19 · TS · Tailwind v4 · Vitest.

**Spec:** `docs/superpowers/specs/2026-12-17-consulta-publica-certificados-design.md`

## Global Constraints

- Idioma do domínio PT-BR (nomes, rotas, mensagens). Commits `tipo(escopo): descricao` em português **sem acentos**, uma linha, **sem trailer de co-autor**.
- Busca por CNPJ: só 14 dígitos com DV válido; 11 dígitos → 422 com a mensagem `consulta por CPF não disponível, fale com o Suporte`; demais inválidos → 422 `CNPJ inválido`.
- Busca por série: `trim` + igualdade sem diferenciar maiúsculas (nunca `LIKE %x%`); resposta **sem** nome, CNPJ, CPF nem patrimônio do dono.
- Só aparelhos `equipamentos_cliente.ativo = true`. Cliente inativo é encontrado.
- Certificado só de OS com fase em `{6, 10, 7, 8}` — lista explícita, negar por padrão: `None`, 4, 5, 9 e qualquer fase desconhecida **não** mostram (revisão de segurança, 17/12/2026). Usar as constantes de `os_workflow`, não números soltos.
- Cliente sem `cgc` e com `cpf`: certificados listados com `url = null`.
- `url` nula quando `CERT_PUBLIC_BASE_URL` vazio (padrão dos links existentes).
- Limite: `CONSULTA_LIMITE = 30` consultas por `CONSULTA_JANELA_MIN = 10` minutos por IP, só nos endpoints `/cnpj` e `/serie`; 429 `muitas consultas, tente em alguns minutos`. IP = **último** endereço de `X-Forwarded-For`, senão `request.client.host`.
- Mensagens assinadas novas: `cv:{certificado_venda_id}`, `certpdf:{ordem_id}`, `certleg:{ordem_id}` — não alterar as existentes (`cert:`, `certgeral:`, `nf:` …).
- Tabelas e models `usuarios_cliente`/`UsuarioCliente` e `solicitacoes`/`Solicitacao` **ficam**; a lista de FKs de `unificar_clientes` não muda.
- Verificação frontend antes de commitar: `npm run lint && npx tsc -b --noEmit && npm run build`. Backend: `pytest -q` (há 4 falhas pré-existentes conhecidas nesta máquina — comparar com o baseline, não com zero).

## Review Focus

- CNPJ com máscara (`05.571.228/0001-xx`), espaços ou 13 dígitos → normaliza ou 422, nunca 500. (Task 3 e Task 5)
- Série com espaço nas pontas e minúsculas encontra o aparelho. (Task 5)
- Aparelho ativo sem certificado nenhum aparece com `certificados: []`; inativo não aparece. (Task 5)
- Sem `CERT_PUBLIC_BASE_URL`: API devolve `url: null` e a página mostra o certificado sem botão. (Task 5 e Task 6)
- PDF do legado com a URL de assinatura antiga não leva imagem quebrada. (Task 2)

---

### Task 1: Links assinados novos

**Files:**
- Create: `backend/app/core/certificado_venda_link.py`, `backend/app/core/certificado_pdf_link.py`, `backend/app/core/certificado_legado_link.py`
- Test: `backend/tests/test_consulta_links.py`

**Interfaces:**
- Produces, em cada módulo (mesmo formato de `certificado_geral_link.py`): `assinar(id: int) -> str`, `verificar(id: int, token: str | None) -> bool`, e
  - `certificado_venda_link.link(cv_id) -> str | None` → `{base}/publico/certificado-venda/{cv_id}?t=…`
  - `certificado_pdf_link.link(ordem_id) -> str | None` → `{base}/publico/certificado-pdf/{ordem_id}?t=…`
  - `certificado_legado_link.link(ordem_id) -> str | None` → `{base}/publico/certificado-legado/{ordem_id}?t=…`

- [ ] **Step 1: Testes** — `test_assina_e_verifica`, `test_token_adulterado_recusa`, `test_mensagens_nao_colidem` (o token de `certpdf` de id 5 não verifica em `certleg`/`cv` de id 5 nem em `certificado_link` `cert:5:C`), `test_link_nulo_sem_base` (monkeypatch `settings.CERT_PUBLIC_BASE_URL = ""`).
- [ ] **Step 2:** rodar `pytest tests/test_consulta_links.py -q` → falha (import).
- [ ] **Step 3:** implementar os três módulos.
- [ ] **Step 4:** rodar de novo → passa.
- [ ] **Step 5:** `git commit -m "feat(consulta): links publicos assinados de certificado de venda, pdf e legado"`

### Task 2: Rotas públicas de download

**Files:**
- Modify: `backend/app/api/publico.py`
- Create: `backend/app/core/certificado_legado.py`
- Test: `backend/tests/test_publico_certificados_consulta.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `GET /publico/certificado-venda/{cv_id}?t=` → PDF de `CertificadoVenda.html` via `html_para_pdf`.
  - `GET /publico/certificado-pdf/{ordem_id}?t=` → `servir_certificado(ordem)` (de `app.api.certificados`).
  - `GET /publico/certificado-legado/{ordem_id}?t=` → PDF de `ordens.certificado` via `html_para_pdf(certificado_legado.preparar_html(html))`.
  - `certificado_legado.preparar_html(html: str) -> str` (puro): troca `https://www.healthsafety.com.br/sistema/images/assinatura.png` (e a variante `http://` e sem `www`) pelo conteúdo de `settings.ASSINATURA_LEGADO_DATA_URI` se preenchido; se vazio, **remove a tag `<img>`** que aponta para ela (o PDF sai sem quadro quebrado). Config nova `ASSINATURA_LEGADO_DATA_URI: str = ""` em `core/config.py`.

- [ ] **Step 1: Testes** — para cada rota: 200 com `application/pdf` (monkeypatch `html_para_pdf` para devolver `b"%PDF-x"`), 403 `link inválido` com token ruim, 404 quando a linha/arquivo/HTML não existe. `preparar_html`: com data URI configurado substitui o `src`; sem, a `<img>` some e o resto do HTML fica igual; HTML sem a URL volta idêntico.
- [ ] **Step 2:** rodar → falha.
- [ ] **Step 3:** implementar (seguir o formato de `baixar_certificado_publico`: `Content-Disposition: inline`).
- [ ] **Step 4:** rodar → passa.
- [ ] **Step 5:** `git commit -m "feat(consulta): download publico de certificado de venda, pdf enviado e legado"`

### Task 3: Núcleo puro da consulta

**Files:**
- Create: `backend/app/core/consulta_publica.py`
- Test: `backend/tests/test_consulta_publica_core.py`

**Interfaces:**
- Produces:
  - `class DocumentoInvalido(ValueError)` com `.mensagem`.
  - `validar_cnpj(texto: str) -> str` — devolve os 14 dígitos; levanta `DocumentoInvalido` com as mensagens das Global Constraints (11 dígitos → CPF; resto → `CNPJ inválido`, inclusive DV errado e 14 dígitos repetidos).
  - `normalizar_serie(texto: str) -> str` — `strip().upper()`; vazio → `DocumentoInvalido("informe o número de série")`.
  - `@dataclass CertItem: tipo: str ('calibracao'|'manutencao'|'venda'); data: date | None; numero: str | None; url: str | None`
  - `os_visivel(fase: int | None) -> bool` — regra de fase das Global Constraints.
  - `ordenar(certs: list[CertItem]) -> list[CertItem]` — mais novo primeiro, `data` nula por último.

- [ ] **Step 1: Testes** — CNPJ válido com e sem máscara; DV errado; `11111111111111`; 11 dígitos → mensagem de CPF; 13 dígitos; série `"  ab12 "` → `"AB12"`; `os_visivel`: 4/5 → False, 6/10/7/8 → True, 9 → False, None → False, 99 → False; `ordenar` com datas nulas.
- [ ] **Step 2–4:** falha → implementar → passa.
- [ ] **Step 5:** `git commit -m "feat(consulta): nucleo puro de validacao e ordenacao da consulta publica"`

### Task 4: Limite de consultas por IP

**Files:**
- Create: `backend/app/core/limite_ip.py`
- Modify: `backend/app/core/config.py` (`CONSULTA_LIMITE: int = 30`, `CONSULTA_JANELA_MIN: int = 10`)
- Test: `backend/tests/test_limite_ip.py`

**Interfaces:**
- Produces:
  - `class LimiteIP: __init__(self, limite: int, janela_s: float, relogio=time.monotonic)`; `permitir(self, ip: str) -> bool` (janela deslizante, `deque` por IP, descarta entradas velhas; thread-safe com `threading.Lock`).
  - `ip_do_request(request: Request) -> str` — último item não vazio de `X-Forwarded-For` (split por vírgula, `strip`), senão `request.client.host`, senão `"desconhecido"`.
  - `exigir_limite(request: Request) -> None` — dependency FastAPI que usa uma instância de módulo `limite_consulta` (lida de settings) e levanta 429 com a mensagem das Global Constraints.

- [ ] **Step 1: Testes** — 30 permitidas e a 31ª não, com relógio falso; após a janela volta a permitir; IPs distintos não se somam; `ip_do_request` com `"1.2.3.4, 10.0.0.9"` → `"10.0.0.9"`; sem cabeçalho → client host.
- [ ] **Step 2–4:** falha → implementar → passa.
- [ ] **Step 5:** `git commit -m "feat(consulta): limite de consultas por ip em memoria"`

### Task 5: API da consulta

**Files:**
- Create: `backend/app/api/consulta_publica.py`, `backend/app/schemas/consulta_publica.py`
- Modify: `backend/app/main.py` (`include_router`)
- Test: `backend/tests/test_consulta_publica_api.py`

**Interfaces:**
- Consumes: Tasks 1, 3, 4; `certificado_link.link_pdf`, `certificado_geral_link.link_certificado_geral`, `calibracao.status_calibracao`.
- Produces (router `prefix="/publico/consulta"`):
  - `GET /cnpj/{cnpj}` (com `Depends(exigir_limite)`) → `ConsultaCnpjOut { nome: str | None, cnpj: str, resumo: {em_dia, vencendo, vencido, sem_data: int}, aparelhos: list[AparelhoOut] }`. Clientes por `clientes.cgc == digitos` (todos os cadastros; frotas juntas; `nome` do primeiro por id). Nenhum → 404 `nenhum cliente com este CNPJ`.
  - `GET /serie/{serie}` (com limite) → `ConsultaSerieOut { aparelhos: list[AparelhoOut] }` com `patrimonio = None`. Nenhum → 404 `nenhum aparelho com esta série`.
  - `GET /gerais` (sem limite) → `list[CertGeralOut { id, nome/descricao (os campos que `CertificadoGeral` tem), data, url }]`.
  - `AparelhoOut { id, descricao (equipamento_descricao), serie, patrimonio, ult_calibragem, prox_calibragem, status, certificados: list[CertItem] }`.
  - Montagem dos certificados de um aparelho (função privada, sem N+1 por aparelho além de uma consulta por fonte para a lista de ids): `os_certificados` C→`calibracao`, M→`manutencao`, de OS `os_visivel`, data = `data_calibracao` da OS (fallback `data_geracao`), numero = `ordens.calib_cert` (só C), url = `certificado_link.link_pdf`; `ordens.pdf_certificado` não vazio → `calibracao` com `certificado_pdf_link`; `ordens.certificado` não vazio **e sem** linha `os_certificados` tipo C na mesma OS → `calibracao` com `certificado_legado_link`; `certificados_venda` → `venda`, data `data_calibracao`, numero `calib_cert`, `certificado_venda_link`. Se o dono não tem `cgc` e tem `cpf`, todas as `url = None`.

- [ ] **Step 1: Testes** (incluir os da Review Focus) — CNPJ inválido 422; CPF 422 com a mensagem; inexistente 404; com máscara encontra; dois cadastros com o mesmo CNPJ juntam frotas; aparelho inativo fora; aparelho sem certificado com lista vazia; OS na fase 5 e na 9 não listam certificado, fase 8 lista; legado e `os_certificados` na mesma OS → só um; série `" abc "` encontra `ABC`; série com 2 aparelhos de clientes diferentes devolve 2 sem nome/patrimônio; dono com CPF → `url` nula; sem `CERT_PUBLIC_BASE_URL` → `url` nula; 31ª consulta → 429 (reinicializar o limitador em fixture); `/gerais` não conta no limite.
- [ ] **Step 2–4:** falha → implementar → passa; depois `pytest -q` completo contra o baseline.
- [ ] **Step 5:** `git commit -m "feat(consulta): endpoints publicos de consulta por cnpj, serie e certificados gerais"`

### Task 6: Página pública da consulta

**Files:**
- Create: `frontend/src/consulta/api.ts`, `frontend/src/consulta/ConsultaPage.tsx`, `frontend/src/consulta/routes.tsx`, `frontend/src/consulta/ConsultaPage.test.tsx`
- Modify: `frontend/src/App.tsx` (rota `/consulta/*` lazy, **fora** de `AppAuthLayout`/`ProtectedRoute`)

**Interfaces:**
- Consumes: Task 5 (formatos JSON acima).
- Produces: rotas `/consulta`, `/consulta/cnpj/:cnpj`, `/consulta/serie/:serie`; `consultaApi.cnpj(doc)`, `consultaApi.serie(s)`, `consultaApi.gerais()` usando a mesma resolução de URL base de `lib/api.ts` (exportar o helper se preciso), **sem** token/refresh.

- [ ] **Step 1: Testes** — link direto `/consulta/cnpj/…` dispara a busca ao abrir; alternar para Série e buscar mostra um cartão por aparelho sem nome do dono; 404/422/429 mostram a mensagem do servidor; certificado com `url: null` aparece sem botão; rodapé lista os gerais.
- [ ] **Step 2–4:** falha → implementar (cartões empilhados mobile-first, selo de status, máscara de CNPJ, cabeçalho Health & Safety, design system de `components/ui/`) → passa.
- [ ] **Step 5:** `npm run lint && npx tsc -b --noEmit && npm run build` e `git commit -m "feat(consulta): pagina publica de consulta de certificados"`

### Task 7: Botão "Link da consulta" na tela do cliente

**Files:**
- Modify: `frontend/src/app/clientes/ClienteDadosTab.tsx`
- Test: `frontend/src/app/clientes/ClienteDadosTab.consulta.test.tsx`

**Interfaces:**
- Produces: botão que copia `${window.location.origin}/consulta/cnpj/${cgc só dígitos}` para a área de transferência e mostra confirmação; visível para toda função interna; ausente quando `cliente.cgc` vazio.

- [ ] **Step 1–4:** teste (com e sem CNPJ; `navigator.clipboard.writeText` chamado com a URL) → implementar → passa.
- [ ] **Step 5:** verificação frontend e `git commit -m "feat(clientes): botao que copia o link da consulta publica"`

### Task 8: Remover o portal

**Files:**
- Delete: `frontend/src/portal/` inteiro, `frontend/src/app/clientes/UsuariosPortalSection.tsx`, `frontend/src/app/clientes/usuarios-portal.api.test.ts`, `backend/app/api/portal.py`, `backend/app/api/usuarios_cliente.py`, `backend/app/schemas/portal.py` (e schemas só do portal), `backend/tests/test_portal.py`, `backend/tests/test_portal_certificado_venda.py`, `backend/tests/test_usuarios_portal.py`
- Modify: `frontend/src/App.tsx`, `frontend/src/app/clientes/ClienteDadosTab.tsx`, `frontend/src/app/clientes/api.ts`, testes de `ClienteLayout`/`ClienteDadosTab.permissao`, `backend/app/main.py`, `backend/app/api/auth.py` (sai `login-portal`, `definir-senha-portal`, ramo `tipo == "cliente"` do refresh), `backend/app/api/deps.py` (sai `get_current_cliente`), `backend/tests/test_auth.py`, `test_funcao_consulta.py`, `test_token_agente.py` e o que mais referenciar.

**Interfaces:**
- Consumes: nada. Produces: refresh com token `tipo == "cliente"` → 401. `get_current_usuario` segue recusando `tipo != "usuario"`.

- [ ] **Step 1:** teste novo em `test_auth.py`: `test_refresh_de_token_cliente_recusado` (cria refresh com `criar_refresh_token(sub="1", tipo="cliente", cliente=1)` → 401).
- [ ] **Step 2:** remover; `grep -rn "portal\|get_current_cliente\|UsuarioCliente\|login-portal" backend/app frontend/src` só deve sobrar models, `unificar_clientes`, comentários que ainda façam sentido e `PropostaModal` (o "portal" de lá é o React portal).
- [ ] **Step 3:** `pytest -q` contra o baseline e verificação frontend completa + `npm test`.
- [ ] **Step 4:** `git commit -m "refactor(portal): remove o portal do cliente e a gestao de usuarios do portal"`

### Task 9: Remover o módulo Solicitações

**Files:**
- Delete: `backend/app/api/solicitacoes.py`, `backend/app/schemas/solicitacoes.py`, `backend/tests/test_solicitacoes.py`, `frontend/src/app/solicitacoes/`
- Modify: `backend/app/main.py`, `backend/app/api/dashboard.py` + `backend/app/schemas/dashboard.py` (sai `solicitacoes_pendentes`), `backend/tests/test_dashboard.py`, `frontend/src/app/routes.tsx`, `frontend/src/layout/Sidebar.tsx` (sai o item; **`IconSolicitacoes` continua**, é usado em "Logs de Integração"), `frontend/src/auth/roles.ts` (`podeAtenderSolicitacao` e testes), `frontend/src/app/dashboard/api.ts`, `frontend/src/app/pages/DashboardPage.tsx`.

- [ ] **Step 1:** remover; `grep -rni "solicitac" backend/app frontend/src` só deve sobrar o model, `models/__init__`, `unificar_clientes`, `ordens.data_solicitacao` e o nome do ícone.
- [ ] **Step 2:** `pytest -q` contra o baseline e verificação frontend completa + `npm test`.
- [ ] **Step 3:** `git commit -m "refactor(solicitacoes): remove o modulo de solicitacoes que so o portal alimentava"`

### Task 10: Documentação e release

**Files:**
- Modify: `CLAUDE.md`, `frontend/src/app/changelog/data.ts`

- [ ] **Step 1:** `CLAUDE.md` — "O que é": uma aplicação interna + a consulta pública (`/consulta`, sem login, CNPJ/série); Autorização: tirar `get_current_cliente`/portal; Convenções de estrutura: tirar `solicitacoes` e `src/portal/`, incluir `src/consulta/`; seção curta "Consulta pública" com as regras das Global Constraints (fase, CPF sem download, limite por IP pelo último `X-Forwarded-For`, `ASSINATURA_LEGADO_DATA_URI`).
- [ ] **Step 2:** changelog `1.73.0` no topo: consulta pública entra; portal e Solicitações saem.
- [ ] **Step 3:** verificação frontend e `git commit -m "docs(changelog): v1.73.0 — consulta publica de certificados, portal removido"` (CLAUDE.md em commit `docs(claude): ...` separado).
