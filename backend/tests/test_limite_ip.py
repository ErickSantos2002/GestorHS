from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core import limite_ip
from app.core.limite_ip import LimiteIP, chave_do_ip, exigir_limite, ip_do_request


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
    assert "ip0" not in l._por_ip
    assert "ip999" in l._por_ip


def test_lru_mantem_ip_recente():
    l = LimiteIP(5, 600, Relogio(), max_ips=2)
    l.permitir("a")
    l.permitir("b")
    l.permitir("a")  # a vira o mais recente
    l.permitir("c")  # expulsa b
    assert "a" in l._por_ip and "c" in l._por_ip and "b" not in l._por_ip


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


def test_xff_com_par_privado_usa_ultimo():
    assert ip_do_request(_req("1.2.3.4, 9.9.9.9", host="10.0.0.2")) == "9.9.9.9"
    assert ip_do_request(_req("1.2.3.4, ", host="172.18.0.2")) == "1.2.3.4"
    assert ip_do_request(_req("8.8.8.8", host="127.0.0.1")) == "8.8.8.8"


def test_xff_forjado_com_par_publico_e_ignorado():
    assert ip_do_request(_req("1.2.3.4", host="8.8.4.4")) == "8.8.4.4"


def test_par_privado_sem_xff_usa_o_par():
    assert ip_do_request(_req(host="10.0.0.2")) == "10.0.0.2"


def test_ipv6_mesmo_64_divide_orcamento():
    assert chave_do_ip("2001:db8:1:2::1") == chave_do_ip("2001:db8:1:2:ffff::9")
    assert chave_do_ip("2001:db8:1:2::1") != chave_do_ip("2001:db8:1:3::1")
    assert chave_do_ip("1.2.3.4") == "1.2.3.4"
    assert chave_do_ip("lixo") == "lixo"


def test_exigir_limite_ipv6_mesmo_64(monkeypatch):
    monkeypatch.setattr(limite_ip, "limite_consulta", LimiteIP(1, 600, Relogio()))
    exigir_limite(_req(host="2001:db8:1:2::1"))
    with pytest.raises(HTTPException):
        exigir_limite(_req(host="2001:db8:1:2::2"))
    exigir_limite(_req(host="2001:db8:1:3::1"))


def test_limite_zero_nunca_deixa_fila_vazia():
    l = LimiteIP(0, 600, Relogio())
    assert l.permitir("a") is False
    assert l.permitir("a") is False
    assert "a" not in l._por_ip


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
