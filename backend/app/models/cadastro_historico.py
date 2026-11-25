from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String

from app.models.database import Base


class CadastroHistorico(Base):
    """Uma linha do historico de alteracoes de um Cliente ou Empresa.

    `cadastro_id` NAO tem FK, de proposito: o historico sobrevive a exclusao e a
    unificacao do cadastro. `alteracoes` e' `{campo: [antes, depois]}`.
    `absorvido_de` separa, no sobrevivente, as linhas que vieram de um cadastro absorvido.
    """
    __tablename__ = "cadastro_historico"
    __table_args__ = (
        CheckConstraint("tipo IN ('cliente', 'empresa')", name="ck_cadastro_historico_tipo"),
        CheckConstraint("acao IN ('criado', 'alterado', 'excluido', 'unificado')",
                        name="ck_cadastro_historico_acao"),
        Index("ix_cadastro_historico_tipo_cadastro_quando", "tipo", "cadastro_id", "quando"),
    )

    id = Column(Integer, primary_key=True)
    tipo = Column(String(10), nullable=False)
    cadastro_id = Column(Integer, nullable=False)
    acao = Column(String(10), nullable=False)
    quando = Column(DateTime(timezone=True), nullable=False,
                    default=lambda: datetime.now(timezone.utc))
    usuario = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    usuario_nome = Column(String(255), nullable=True)
    origem = Column(String(255), nullable=False)
    alteracoes = Column(JSON, nullable=False)
    # Linha que veio de um cadastro absorvido por `unificar_clientes`: o id dele (sem FK,
    # o absorvido foi apagado). Nulo = historico do proprio cadastro.
    absorvido_de = Column(Integer, nullable=True)
