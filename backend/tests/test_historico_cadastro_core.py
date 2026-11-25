import json
from datetime import date

from app.core.historico_cadastro import campos_monitorados, diff, snapshot, tipo_de
from app.models.cliente import Cliente
from app.models.empresa import Empresa


def test_campos_ignora_tecnicos():
    campos = campos_monitorados(Empresa)
    for c in ("tiny_status", "updated_at", "id"):
        assert c not in campos
    assert "endereco" in campos and "cliente" in campos


def test_diff_vazio_igual_nulo():
    assert diff({"bairro": None}, {"bairro": ""}) == {}


def test_diff_detecta_mudanca():
    assert diff({"cep": "29000000"}, {"cep": "29168000"}) == {"cep": ["29000000", "29168000"]}


def test_snapshot_serializa_data():
    c = Cliente(nome="X", datcad=date(2026, 11, 25))
    assert snapshot(c)["datcad"] == "2026-11-25"
    json.dumps(snapshot(c))


def test_tipo_de():
    assert tipo_de(Cliente()) == "cliente"
    assert tipo_de(Empresa()) == "empresa"
    assert tipo_de(object()) is None


def test_diff_campo_so_no_depois():
    assert diff({}, {"x": "a"}) == {"x": [None, "a"]}


def test_normalizar_so_espacos_vira_nulo():
    from app.core.historico_cadastro import normalizar
    assert normalizar("   ") is None
