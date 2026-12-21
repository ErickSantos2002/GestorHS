# Migrações Alembic

> Detalhe movido do CLAUDE.md da raiz (dez/2026).

Migrações em `backend/alembic/versions/`, padrão `NNNN_descricao.py`, cada uma com um propósito único e nomeado.

Aplicadas em produção (`0001`–`0035`; conferido em 21/12/2026 na tabela `alembic_version` de `erick_gestorhs-banco`): auth, schema de OS, solicitações, caixas, certificados (modelo, por-OS, cert_overrides, configuração e cilindros), propostas, nota fiscal em PDF+XML, o registro de manutenção, as notas fiscais por caixa (`0029`, com backfill), as empresas (filiais) com o destinatário da proposta (`0030`), o estado do espelhamento da empresa no Tiny ERP (`0031`, aditiva), o mesmo estado para o Cliente destinatário de proposta (`0032`, aditiva, 23/09/2026), a função Consulta (`0033`), o histórico de alterações de Cliente/Empresa (`0034`, cria `cadastro_historico`, aditiva, 25/11/2026) e o faturamento em outro CNPJ (`0035`, aditiva).

Regra: migração que o código exige para ler ou gravar entra em produção **ANTES** do deploy. Exemplos: a `0034` (o histórico não é best-effort — sem a tabela, todo commit que toque em Cliente/Empresa estoura) e a `0035` (o model seleciona as novas colunas de `propostas`, então sem ela toda leitura de proposta estoura).
