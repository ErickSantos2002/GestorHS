# Consulta pública de certificados (e remoção do portal) — design

Data: 17/12/2026 · Status: aguardando aprovação do Erick

## Por que

O Suporte entrega certificado de calibração ao cliente à mão, um por um, e o cliente
pede de novo sempre que precisa. A tentativa anterior de dar autonomia ao cliente, o
portal (`/portal`), não pegou: o login por **CNPJ + usuário + senha** é complicado
demais, e a equipe precisa criar cada usuário. Hoje são 4 usuários de portal (2 de
demonstração, Gerdau e CPA Armazéns) para 1.605 clientes com aparelho ativo.

O dono e o coordenador de Qualidade decidiram que os dados de calibração **são
públicos, não sigilosos**: certificado de calibração é um documento que o cliente
mostra a terceiros (fiscalização, auditoria). Então a entrega passa a ser uma
**página pública de consulta, sem login**.

Sucesso = o Suporte para de mandar PDF à mão e passa a mandar o endereço da
consulta (ou um link direto já preenchido), e o cliente volta sozinho quando precisa.

## Objetivos

1. Página pública `/consulta` no frontend do GestorHS, sem login, boa no celular
   (o cliente abre pelo WhatsApp), com **duas buscas independentes**:
   - **por CNPJ** → a frota daquele cliente, cada aparelho com status da calibração e
     os certificados para baixar;
   - **por número de série** → aquele aparelho, com os certificados dele.
2. Link direto já preenchido, para o Suporte mandar e para um eventual QR code na
   etiqueta: `/consulta/cnpj/<14 dígitos>` e `/consulta/serie/<série>`.
3. Botão na tela do cliente (`/app`) que copia o link direto da consulta daquele CNPJ.
4. **Remover o portal** e o módulo **Solicitações** (que só o portal alimentava).

## Não-objetivos

- Pedido de recalibração, andamento de OS, nota fiscal, proposta ou valores na página
  pública. Ela mostra **só o que já está certificado**.
- Consulta por **CPF**. CPF é dado pessoal (LGPD); a busca aceita só CNPJ. São 4
  clientes pessoa física — continuam atendidos pelo Suporte ou pela busca por série.
- Apagar tabelas. `usuarios_cliente` e `solicitacoes` ficam no banco; só o código sai.
- QR code impresso na etiqueta (o link direto deixa a porta aberta; a etiqueta é
  outra conversa).

## Anti-objetivos (falharia mesmo funcionando)

- **Virar uma lista da carteira de clientes.** Sem limite, dá para varrer CNPJ por
  CNPJ e copiar quem são os clientes e o que têm. Daí o limite de consultas por IP.
- **Mostrar o aparelho errado na busca por série.** Já houve busca por série trazendo
  cliente errado (série igual em marcas diferentes; 16 séries repetidas entre
  aparelhos ativos hoje). A busca por série mostra marca/modelo de cada resultado para
  a pessoa escolher, e **não mostra o nome do dono**.
- **Expor dado de contato ou comercial na página** (endereço, telefone, e-mail,
  valores, OS). O PDF do certificado continua trazendo nome, CNPJ e endereço do
  cliente — aceito, ver "Pessoa física" abaixo para a exceção.

## Abordagens consideradas

| | Abordagem | Troca | Decisão |
|---|---|---|---|
| A | **Página pública dentro do GestorHS** (rota `/consulta` + endpoints em `/publico/consulta`) | Reaproveita `status_calibracao`, links assinados e o deploy; exige criar limite por IP, que o GestorHS não tem | **Escolhida** |
| B | Transformar o `/portal` na consulta | Aproveita telas, mas o portal é amarrado a login/tenant por token; desmontar custa mais que fazer do zero | Descartada |
| C | Página no site institucional consumindo a API | Endereço conhecido do cliente, mas duas bases e dependência de quem cuida do site | Descartada — A pode ser linkada/embutida do site depois |

Antes disso, o modelo de acesso também foi decidido: **link fixo por cliente**
(token por cadastro) e **código por e-mail** foram considerados e substituídos pela
consulta aberta por CNPJ/série, por decisão do dono e da Qualidade (dados públicos).

## Design

### Backend — `app/api/consulta_publica.py` (router novo, `include_router` em `main.py`)

**`GET /publico/consulta/cnpj/{cnpj}`**
- Normaliza para dígitos. Exige 14 dígitos **e** dígito verificador válido → senão
  422 com mensagem legível. 11 dígitos → 422 "consulta por CPF não disponível, fale
  com o Suporte".
- Procura em `clientes.cgc` (igualdade exata dos 14 dígitos). Nenhum → 404
  "nenhum cliente com este CNPJ". Mais de um cadastro com o mesmo CNPJ (hoje há 1
  caso, duplicado ainda não unificado) → junta as frotas numa resposta só.
- Resposta: `nome` (razão social), `cnpj`, contagens por status
  (`em_dia`/`vencendo`/`vencido`/`sem_data`) e `aparelhos[]`.
- Só aparelhos **ativos** (`equipamentos_cliente.ativo`).

**`GET /publico/consulta/serie/{serie}`**
- `trim` + comparação sem diferenciar maiúsculas, **igualdade exata** (não `ILIKE
  %x%`: busca parcial é varredura). Vazio → 422. Nenhum → 404.
- Devolve `aparelhos[]` no mesmo formato, **sem** nome/CNPJ do dono e **sem**
  patrimônio (é o número interno do cliente).

**Formato de cada aparelho:** `id`, marca/modelo (`equipamento_descricao`), `serie`,
`patrimonio` (só na busca por CNPJ), `ult_calibragem`, `prox_calibragem`, `status`
(via `status_calibracao()` — reutilizar, não recalcular), `certificados[]` do mais
novo para o mais antigo: `tipo` (`calibracao` | `manutencao` | `venda`), `data`,
`numero` (`calib_cert` quando houver), `url` (link público assinado do PDF).

**De onde vêm os certificados de um aparelho**
1. `os_certificados` (tipos `C` e `M`) das OS do aparelho
   (`ordens.equipamento_cliente`), **só de OS já fora do laboratório e não
   cancelada**: fase em {6, 10, 7, 8} (lista explícita; ver Decisões menores). Certificado
   ainda no laboratório pode ser regerado; não deve sair publicamente. Usar
   `posicao()`, nunca ID cru (o Financeiro é 10). Link: `certificado_link.link_pdf`
   (já existe, mesmo usado nos cards do TaskHS).
2. `certificados_venda` do aparelho → precisa de **link público novo**
   (`/publico/certificado-venda/{id}?t=`), assinado com mensagem própria
   (`cv:{id}`) que não colide com as existentes.
3. `ordens.pdf_certificado` (PDF enviado por upload, 35 OS) → **link público novo**
   (`/publico/certificado-pdf/{ordem_id}?t=`, mensagem `certpdf:{ordem_id}`),
   servindo pelo mesmo caminho de `servir_certificado`.
4. **Certificados do legado** (`ordens.certificado`, HTML de ~10.300 OS anteriores ao
   go-live) → **entram** (decidido 17/12/2026). Link público novo
   (`/publico/certificado-legado/{ordem_id}?t=`, mensagem `certleg:{ordem_id}`), que
   converte o HTML em PDF na hora com `html_para_pdf` (o mesmo caminho dos
   `os_certificados`). `tipo` na resposta = `calibracao`; data = `ordens.data_calibracao`;
   número = `ordens.calib_cert`. Mesmo filtro de fase (na amostra, 299 de 300 estão na
   fase 8 e 1 na 9 — a cancelada sai). OS que tem os dois (`certificado` legado **e**
   linha em `os_certificados`; hoje 1) mostra só o de `os_certificados`.
   - ⚠️ **Assinatura quebrada.** O HTML legado aponta a assinatura para
     `https://www.healthsafety.com.br/sistema/images/assinatura.png`, que hoje
     redireciona para um 404 — o PDF renderiza com o quadro da imagem vazio (conferido
     numa amostra em 17/12/2026; é a única imagem externa nas 300 amostradas). Na hora
     de renderizar, trocar essa URL por um arquivo servido pelo próprio GestorHS (ou
     embutido em `data:`). **O arquivo da assinatura original precisa vir do Erick /
     Qualidade** — não inventar nem trocar pela assinatura dos modelos novos sem
     confirmação, porque é a assinatura do responsável na época.

**Pessoa física:** o PDF de certificado imprime nome, documento e endereço do dono
(`[nomecli]`, `[cnpj]`, `[endcli]`). Para cliente **com CPF e sem CNPJ**, os
certificados aparecem na lista (tipo, data, número) **sem `url`** — o download não é
oferecido, para o CPF não sair pela consulta pública. Para cliente com CNPJ, o PDF sai
como sempre saiu (decidido 17/12/2026: é o documento que o cliente mostra a terceiros).

**Certificados gerais** (`certificados_gerais`, 6 hoje — ex.: certificado do gás
padrão): `GET /publico/consulta/gerais` devolve todos, com o link assinado que já
existe (`certificado_geral_link`). A página mostra numa seção "Certificados da
Health & Safety" no rodapé, nas duas buscas e também sem busca nenhuma. Não conta no
limite por IP (é sempre a mesma lista).

Sem `CERT_PUBLIC_BASE_URL` configurado, `url` sai nulo e a tela mostra o certificado
sem botão de download (mesmo comportamento dos cards do TaskHS).

**Limite de consultas por IP** — só nos dois endpoints de consulta (os downloads já
exigem assinatura). Janela deslizante em memória, por exemplo 30 consultas a cada
10 min por IP; acima disso, 429 com mensagem "muitas consultas, tente em alguns
minutos". Memória basta: a API roda num container só no EasyPanel. O IP vem do
**último** endereço de `X-Forwarded-For` — o que o Traefik do EasyPanel acrescenta; o
primeiro é o que o visitante manda e permitiria driblar o limite trocando o cabeçalho
a cada chamada — e cai em `request.client.host` sem o cabeçalho. *(Decisão minha;
conferir em produção, com uma chamada de teste, que o último endereço é mesmo o IP
real e não o de outro proxy à frente.)* Valores em `config.py`
(`CONSULTA_LIMITE`, `CONSULTA_JANELA_MIN`).

Não registra quem consultou além do log normal de acesso.

### Frontend — `src/consulta/`

- Rota pública **fora** de `/app` e de qualquer `ProtectedRoute`, lazy-loaded como as
  outras árvores: `/consulta`, `/consulta/cnpj/:cnpj`, `/consulta/serie/:serie`. O
  link direto já dispara a busca ao abrir.
- Uma página, dois modos (alternância CNPJ | Série), campo com máscara de CNPJ,
  resultado como **cartões empilhados** (não tabela — é celular), com selo de status
  e os certificados como botões de PDF. Cabeçalho com a marca Health & Safety.
- Busca por série com mais de um resultado: um cartão por aparelho, marca/modelo em
  destaque para a pessoa reconhecer o dela.
- Mensagens claras para 404, 422 (CNPJ inválido / CPF) e 429.
- Usa a mesma resolução de URL da API de `lib/api.ts`, mas **sem** token nem refresh.

**Botão "Link da consulta"** na tela do cliente (`/app`, aba de dados): copia
`<origem>/consulta/cnpj/<cgc>`. Visível para toda função interna; escondido quando o
cliente não tem CNPJ (CPF).

### Remoção do portal

Sai:
- Frontend: `src/portal/` inteiro, a rota `/portal/*` em `App.tsx`,
  `UsuariosPortalSection.tsx` e sua chamada em `ClienteDadosTab.tsx`, a API de usuários
  do portal em `clientes/api.ts`, e os testes correspondentes.
- Backend: `api/portal.py`, `api/usuarios_cliente.py`, `POST /auth/login-portal`,
  `POST /auth/definir-senha-portal`, o ramo `tipo == "cliente"` do refresh (refresh de
  token de cliente passa a dar 401), `get_current_cliente` em `deps.py`, schemas só do
  portal, e os testes correspondentes. `get_current_usuario` continua recusando token
  `tipo != "usuario"` — tokens de cliente já emitidos morrem sozinhos.
- `/portal` sem rota cai no `*` → `/app` (login da equipe). Aceitável: ninguém usa.

Fica: models `UsuarioCliente` e `Solicitacao` e as tabelas (o `unificar_clientes`
reaponta `usuarios_cliente.cliente` e `solicitacoes.cliente`; a lista de 15 FKs dele
não muda).

### Remoção do módulo Solicitações

A tabela `solicitacoes` está **vazia desde sempre** — só o portal criava pedido.
Sai: `api/solicitacoes.py`, `schemas/solicitacoes.py`, `src/app/solicitacoes/`, a rota
e o item do menu (`Sidebar.tsx`), `podeAtenderSolicitacao` e afins em `roles.ts`, o
card/contador `solicitacoes_pendentes` do dashboard (backend e frontend) e os testes.

### Documentação

- `CLAUDE.md`: tirar o Portal da seção "O que é" (passa a ser uma aplicação + a
  consulta pública), o `get_current_cliente` da seção de autorização e o módulo
  `solicitacoes`/`src/portal/` das convenções; descrever a consulta pública.
- Changelog (`data.ts`) com versão nova: consulta pública entra, portal e Solicitações
  saem.
- O Suporte avisa Gerdau e CPA (usuários reais do portal) do endereço novo.

## Pendências

- O arquivo original da assinatura dos certificados do legado (ver item 4 das fontes).
  Sem ele a funcionalidade vai ao ar com o quadro vazio nesses PDFs.

## Decisões menores (minhas)

- O filtro de fase é **lista explícita** (negar por padrão): só as fases 6, 10, 7 e 8
  mostram certificado; `fase` nula ou desconhecida **não** mostra. Em 17/12/2026 não
  havia nenhuma OS com fase nula ou fora de 4–10 em produção, então a regra não esconde
  nada hoje — e uma fase nova não vaza certificado sem alguém decidir.
- Cliente **inativo** é encontrado pela busca por CNPJ: os certificados dele continuam
  válidos para quem precisa mostrá-los.

## Deixado para quem implementa

- Layout visual da página (seguir o design system de `components/ui/`).
- Números exatos do limite por IP, dentro da ideia acima.
- Organização interna dos testes, desde que cubram: CNPJ inválido/CPF/inexistente,
  duplicado juntando frotas, série com múltiplos resultados sem dono, filtro de fase
  dos certificados (OS no laboratório e cancelada não aparecem), links assinados novos
  (válido, adulterado, mensagens sem colisão), cliente CPF sem `url`, legado
  preferindo `os_certificados` quando há os dois, gerais fora do limite e o 429.
