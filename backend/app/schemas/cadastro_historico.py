from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class HistoricoOut(BaseModel):
    """Uma linha do historico do cadastro. Cada `alteracoes[campo]` e' `[antes, depois]`,
    onde um lado e' escalar ou, na matriz da Empresa, `{"id", "nome"}`."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    acao: str
    quando: datetime
    usuario_nome: str | None = None
    origem: str
    alteracoes: dict[str, list[Any]]
    absorvido_de: int | None = None
