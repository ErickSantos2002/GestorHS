# Certificado legado remontado no visual novo (design curto)

**Por quê:** a consulta pública entrega 10.292 certificados do sistema antigo
(`ordens.certificado`, HTML do CKEditor), com visual pobre (Times, cinza, espaços em branco).

**Decidido com o Erick (17/12/2026):** opção 2 — **remontar** no visual do modelo novo, não
só trocar o CSS. Protótipo aprovado no companion.

- **Mesmo texto e dados do original**, extraídos do HTML: cliente, CNPJ, equipamento,
  modelo, marca, série, data da verificação, data da venda, condições ambientais (quando
  houver), procedimento, padrão, resultados (tabela como está), notas, data da emissão e o
  signatário escrito (quando houver).
- Seções numeradas, cabeçalho em quadro com o logo, "CERTIFICADO DE CALIBRAÇÃO", data de
  emissão e nº de série. **Sem** o código EPS-LAB-002 / revisão (é o documento controlado
  atual, não o que emitiu esses) — decisão minha.
- Campo vazio no original sai "—"; nada é inventado.
- **Assinatura:** a imagem antiga dá 404. Linha de assinatura com o nome escrito no original
  ou "Responsável técnico"; com `ASSINATURA_LEGADO_DATA_URI` preenchido, a imagem entra.
- **Fallback:** se a extração falhar (campos obrigatórios ausentes), sai o HTML antigo como
  hoje (`preparar_html`). Nunca um certificado quebrado.
- Só na renderização (rota pública `/publico/certificado-legado`); o banco não muda.

**Abordagens:** trocar só o CSS (descartada pelo Erick); preencher o modelo EPS-LAB-002
(descartada: exigiria dados que o legado não tem — seria inventar).

**Cuidado registrado:** é reapresentar documento de qualidade já emitido em outro formato;
o conteúdo é preservado literalmente. Variações: 9.605 com "Status" e 701 com tabela de
valores (mais 1 isolada).
