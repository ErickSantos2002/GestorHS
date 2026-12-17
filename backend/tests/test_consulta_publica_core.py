from datetime import date

import pytest

from app.core.consulta_publica import (
    CertItem,
    DocumentoInvalido,
    normalizar_serie,
    ordenar,
    os_visivel,
    validar_cnpj,
)


def test_cnpj_valido_com_e_sem_mascara():
    assert validar_cnpj("11.222.333/0001-81") == "11222333000181"
    assert validar_cnpj("11222333000181") == "11222333000181"


@pytest.mark.parametrize("texto", ["11222333000182", "11111111111111", "1122233300018", "", "11.222.333/0001-8²", "１１２２２３３３０００１８１"])
def test_cnpj_invalido(texto):
    with pytest.raises(DocumentoInvalido) as e:
        validar_cnpj(texto)
    assert e.value.mensagem == "CNPJ inválido"


def test_cpf_tem_mensagem_propria():
    with pytest.raises(DocumentoInvalido) as e:
        validar_cnpj("123.456.789-09")
    assert e.value.mensagem == "consulta por CPF não disponível, fale com o Suporte"


def test_normalizar_serie():
    assert normalizar_serie("  ab12 ") == "AB12"
    with pytest.raises(DocumentoInvalido) as e:
        normalizar_serie("   ")
    assert e.value.mensagem == "informe o número de série"


@pytest.mark.parametrize(
    "fase,esperado",
    [(4, False), (5, False), (6, True), (10, True), (7, True), (8, True), (9, False), (None, False), (99, False)],
)
def test_os_visivel(fase, esperado):
    assert os_visivel(fase) is esperado


def test_ordenar_mais_novo_primeiro_nulos_por_ultimo():
    a = CertItem("calibracao", date(2026, 1, 1), "A", None)
    b = CertItem("venda", None, "B", None)
    c = CertItem("manutencao", date(2026, 5, 1), "C", None)
    assert [x.numero for x in ordenar([a, b, c])] == ["C", "A", "B"]


@pytest.mark.parametrize("texto", ["AB\x00C", "AB\tC", "AB\nC", "A" * 51])
def test_serie_invalida(texto):
    with pytest.raises(DocumentoInvalido):
        normalizar_serie(texto)


def test_serie_limite_50():
    assert normalizar_serie("a" * 50) == "A" * 50
