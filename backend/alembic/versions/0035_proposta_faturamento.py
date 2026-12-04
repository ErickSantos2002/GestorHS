"""proposta faturada em outro CNPJ

Aditiva: tres colunas em `propostas` (faturar_cliente, faturar_empresa e a copia
congelada `faturamento`). As FKs sao SET NULL, como `cliente` e `empresa`.
"""
import sqlalchemy as sa
from alembic import op

revision = "0035_proposta_faturamento"
down_revision = "0034_cadastro_historico"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("propostas", sa.Column("faturar_cliente", sa.Integer(), nullable=True))
    op.add_column("propostas", sa.Column("faturar_empresa", sa.Integer(), nullable=True))
    op.add_column("propostas", sa.Column("faturamento", sa.JSON(), nullable=True))
    op.create_foreign_key("propostas_faturar_cliente_fkey", "propostas", "clientes",
                          ["faturar_cliente"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("propostas_faturar_empresa_fkey", "propostas", "empresas",
                          ["faturar_empresa"], ["id"], ondelete="SET NULL")
    op.create_index("ix_propostas_faturar_cliente", "propostas", ["faturar_cliente"])
    op.create_index("ix_propostas_faturar_empresa", "propostas", ["faturar_empresa"])


def downgrade():
    op.drop_index("ix_propostas_faturar_empresa", table_name="propostas")
    op.drop_index("ix_propostas_faturar_cliente", table_name="propostas")
    op.drop_constraint("propostas_faturar_empresa_fkey", "propostas", type_="foreignkey")
    op.drop_constraint("propostas_faturar_cliente_fkey", "propostas", type_="foreignkey")
    op.drop_column("propostas", "faturamento")
    op.drop_column("propostas", "faturar_empresa")
    op.drop_column("propostas", "faturar_cliente")
