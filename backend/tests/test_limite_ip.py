from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core import limite_ip
from app.core.limite_ip import LimiteIP, exigir_limite, ip_do_request


class Relogio:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def _req(xff=None, host=None):
    headers = {"x-forwarded-for": xff} if xff is not None else {}
    client = SimpleNamespace(host=host) if host else None
    return SimpleNamespace(headers=headers, client=client)


def test_limite_30_e_a_31_nao():
    r = Relogio()
    l = LimiteIP(30, 600, r)
    assert all(l.permitir("1.1.1.1") for _ in range(30))
    assert l.permitir("1.1.1.1") is False


def test_volta_a_permitir_apos_a_janela():
    r = Relogio()
    l = LimiteIP(2, 600, r)
    assert l.permitir("a") and l.permitir("a")
    assert not l.permitir("a")
    r.t = 601
    assert l.permitir("a")


def test_ips_distintos_nao_se_somam():
    l = LimiteIP(1, 600, Relogio())
    assert l.permitir("a")
    assert l.permitir("b")
    assert not l.permitir("a")


def test_memoria_limitada_por_ips_distintos():
    l = LimiteIP(1, 600, Relogio(), max_ips=100)
    for i in range(1000):
        l.permitir(f"ip{i}")
    assert len(l._por_ip) <= 100


def test_entrada_vazia_e_descartada():
    r = Relogio()
    l = LimiteIP(1, 10, r)
    l.permitir("a")
    r.t = 100
    l.permitir("b")  # poda "a"
    assert "a" not in l._por_ip


def test_reiniciar():
    l = LimiteIP(1, 600, Relogio())
    l.permitir("a")
    l.reiniciar()
    assert l.permitir("a")


def test_ip_ultimo_do_xff():
    assert ip_do_request(_req("1.2.3.4, 10.0.0.9")) == "10.0.0.9"
    assert ip_do_request(_req("1.2.3.4, ")) == "1.2.3.4"


def test_ip_sem_cabecalho():
    assert ip_do_request(_req(host="9.9.9.9")) == "9.9.9.9"
    assert ip_do_request(_req()) == "desconhecido"


def test_exigir_limite_429(monkeypatch):
    monkeypatch.setattr(limite_ip, "limite_consulta", LimiteIP(1, 600, Relogio()))
    exigir_limite(_req(host="1.1.1.1"))
    with pytest.raises(HTTPException) as e:
        exigir_limite(_req(host="1.1.1.1"))
    assert e.value.status_code == 429
    assert e.value.detail == "muitas consultas, tente em alguns minutos"
