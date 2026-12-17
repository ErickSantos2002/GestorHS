# Consulta pública — paginação e filtros da frota (design curto)

**Por quê:** na busca por CNPJ a tela lista a frota inteira de uma vez, com todos os
certificados de cada aparelho. A maior frota tem 217 aparelhos (outras 180 e 146): o
cliente grande rola demais. Mediana é 2 aparelhos, então a mudança não pode atrapalhar o
caso pequeno.

**Decidido com o Erick (17/12/2026), só frontend — a API já devolve a frota inteira:**
1. Paginação de **10 aparelhos por página**: "Anterior / Próxima" e "1–10 de 217"; ao trocar
   de página, rola para o topo da lista. Sem controles quando cabe numa página.
2. Os badges do resumo viram **filtro por status** (clicar filtra, clicar de novo desfaz).
3. Campo **"Filtrar por série ou patrimônio"** dentro da frota (contém, sem diferenciar
   maiúscula).
4. **Ordem:** vencido → vencendo → em dia → sem data (estável dentro do grupo).
5. Cartão mostra só o **certificado mais recente de cada tipo**; os demais ficam em
   "Ver anteriores (N)", que expande.

Filtro e página são estado da tela, **não da URL**: o link do Suporte abre a frota inteira
na página 1. Mudar filtro volta à página 1; nova busca zera tudo. A busca por série
(normalmente 1 aparelho) usa o mesmo cartão e a mesma ordenação.

**Abordagens consideradas:** paginar no servidor (exigiria mudar API e limite por IP, sem
ganho: a maior resposta é pequena) e rolagem infinita (pior para achar um aparelho e para
voltar). Ficou a paginação no cliente.

**Deixado ao construtor:** a lógica pura (ordenar, filtrar, paginar, separar o mais recente
por tipo) vai num módulo próprio testado isolado.

## Visual (aprovado em 17/12/2026, montado pelo Erick no companion)

Escolhas por parte: cabeçalho **faixa com logo centralizado e título** ("Certificados dos
seus aparelhos" / "Calibração e manutenção — Health & Safety") com a busca **em abas
CNPJ/Série** dentro dela; resumo em **4 blocos grandes** clicáveis (2×2 no celular) e a
linha "Mostrando só X · ver todos" quando filtrado; aparelhos em **grade de cartões**
(1 / 2 / 3 colunas); certificados **último + "Ver anteriores (N)"**; navegação por
**números de página** com reticências e seletor **9 / 18 / 36 por página** (múltiplos de 3,
ajuste meu, para a última linha da grade não ficar quebrada — substitui o 10 fixo);
paleta **escuro + verde** do GestorHS. Página larga (~1100px) em vez da coluna estreita.
