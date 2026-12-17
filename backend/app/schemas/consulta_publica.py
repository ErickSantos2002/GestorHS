from datetime import date

from pydantic import BaseModel


class CertItemOut(BaseModel):
    tipo: str
    data: date | None = None
    numero: str | None = None
    url: str | None = None


class AparelhoOut(BaseModel):
    id: int
    descricao: str | None = None
    serie: str | None = None
    patrimonio: str | None = None
    ult_calibragem: date | None = None
    prox_calibragem: date | None = None
    status: str
    certificados: list[CertItemOut]


class ResumoOut(BaseModel):
    em_dia: int = 0
    vencendo: int = 0
    vencido: int = 0
    sem_data: int = 0


class ConsultaCnpjOut(BaseModel):
    nome: str | None = None
    cnpj: str
    resumo: ResumoOut
    aparelhos: list[AparelhoOut]


class ConsultaSerieOut(BaseModel):
    aparelhos: list[AparelhoOut]


class CertGeralOut(BaseModel):
    id: int
    nome: str
    data: date | None = None
    url: str | None = None
