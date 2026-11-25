"""historico de alteracoes do cadastro de cliente e empresa

Cria `cadastro_historico`. Aditiva: so acrescenta. `cadastro_id` fica sem FK
de proposito (o historico sobrevive a exclusao e a unificacao do cadastro).
"""
import sqlalchemy as sa
from alembic import op

revision = "0034_cadastro_historico"
down_revision = "0033_funcao_consulta"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cadastro_historico",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tipo", sa.String(10), nullable=False),
        sa.Column("cadastro_id", sa.Integer(), nullable=False),
        sa.Column("acao", sa.String(10), nullable=False),
        sa.Column("quando", sa.DateTime(timezone=True), nullable=False),
        sa.Column("usuario", sa.Integer(), sa.ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True),
        sa.Column("usuario_nome", sa.String(100), nullable=True),
        sa.Column("origem", sa.String(100), nullable=False),
        sa.Column("alteracoes", sa.JSON(), nullable=False),
        sa.CheckConstraint("tipo IN ('cliente', 'empresa')", name="ck_cadastro_historico_tipo"),
        sa.CheckConstraint("acao IN ('criado', 'alterado', 'excluido', 'unificado')",
                           name="ck_cadastro_historico_acao"),
    )
    op.create_index("ix_cadastro_historico_id", "cadastro_historico", ["id"])
    op.create_index("ix_cadastro_historico_tipo_cadastro_quando", "cadastro_historico",
                    ["tipo", "cadastro_id", "quando"])


def downgrade():
    op.drop_table("cadastro_historico")
