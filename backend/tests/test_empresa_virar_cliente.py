"""Transformar uma Empresa (filial) em Cliente: o CNPJ passa a ter frota propria."""
import pytest

from app.core import empresa_servico as es
from app.models import Cliente, Empresa, Proposta
from app.models.cadastro_historico import CadastroHistorico

CNPJ_MATRIZ = "08857492000148"
CNPJ_FILIAL = "36312056000552"


def _cenario(db, **kw):
    matriz = Cliente(nome="Unidas", cgc=CNPJ_MATRIZ)
    db.add(matriz); db.flush()
    dados = dict(nome="Vix Filial", cgc=CNPJ_FILIAL, cliente=matriz.id, cep="62670000",
                 endereco="Rod. CE 085", numero="10", bairro="Pecem", municipio="Sao Goncalo",
                 estado="CE", email="vix@x.com", telefone="85 9999-0000", insc_est="123",
                 tiny_id=610537624, tiny_status="enviada")
    dados.update(kw)
    emp = Empresa(**dados)
    db.add(emp); db.flush()
    return matriz, emp


def test_cria_cliente_com_os_dados_e_apaga_a_empresa(db_session):
    _, emp = _cenario(db_session)
    eid = emp.id
    cli = es.transformar_em_cliente(db_session, emp)
    db_session.commit()

    assert db_session.get(Empresa, eid) is None
    assert cli.id is not None
    assert (cli.nome, cli.cgc, cli.cpf) == ("Vix Filial", CNPJ_FILIAL, None)
    assert (cli.cep, cli.endereco, cli.numero, cli.bairro) == ("62670000", "Rod. CE 085", 10, "Pecem")
    assert (cli.municipio, cli.estado, cli.email) == ("Sao Goncalo", "CE", "vix@x.com")
    assert (cli.telefones, cli.insc_est, cli.ativo) == ("85 9999-0000", "123", True)
    # mesmo CNPJ = mesmo contato no Tiny: o cliente adota, sem chamada nova
    assert (cli.tiny_id, cli.tiny_status) == (610537624, "enviada")
    assert cli.datcad is not None


def test_empresa_com_cpf_vira_cliente_com_cpf(db_session):
    _, emp = _cenario(db_session, cgc=None, cpf="12345678909", tiny_id=None, tiny_status=None)
    cli = es.transformar_em_cliente(db_session, emp)
    assert (cli.cgc, cli.cpf) == (None, "12345678909")
    assert cli.tiny_id is None and cli.tiny_status is None


def test_proposta_destinada_a_empresa_fica_na_matriz(db_session):
    """Os aparelhos da proposta sao da frota da matriz: ela continua a matriz,
    e a copia congelada do destinatario segura o PDF."""
    matriz, emp = _cenario(db_session)
    p = Proposta(numero=72, cliente=matriz.id, empresa=emp.id,
                 destinatario={"nome": "Vix Filial", "documento": CNPJ_FILIAL})
    db_session.add(p); db_session.flush()

    es.transformar_em_cliente(db_session, emp)
    db_session.commit(); db_session.refresh(p)

    assert (p.cliente, p.empresa) == (matriz.id, None)
    assert p.destinatario["nome"] == "Vix Filial"


def test_proposta_sem_matriz_passa_para_o_novo_cliente(db_session):
    _, emp = _cenario(db_session, cliente=None)
    p = Proposta(numero=80, cliente=None, empresa=emp.id)
    db_session.add(p); db_session.flush()

    cli = es.transformar_em_cliente(db_session, emp)
    db_session.commit(); db_session.refresh(p)

    assert (p.cliente, p.empresa) == (cli.id, None)


def test_faturamento_na_empresa_passa_para_o_novo_cliente(db_session):
    matriz, emp = _cenario(db_session)
    outro = Cliente(nome="Outro", cgc="11222333000181"); db_session.add(outro); db_session.flush()
    p = Proposta(numero=90, cliente=outro.id, faturar_empresa=emp.id,
                 faturamento={"nome": "Vix Filial"})
    db_session.add(p); db_session.flush()

    cli = es.transformar_em_cliente(db_session, emp)
    db_session.commit(); db_session.refresh(p)

    assert (p.faturar_cliente, p.faturar_empresa) == (cli.id, None)
    assert p.faturamento == {"nome": "Vix Filial"}


def test_documento_ja_em_cliente_recusa(db_session):
    _, emp = _cenario(db_session)
    db_session.add(Cliente(nome="Duplicado", cgc=CNPJ_FILIAL)); db_session.flush()
    with pytest.raises(es.DocumentoDuplicado):
        es.transformar_em_cliente(db_session, emp)


# --- API ----------------------------------------------------------------------

def test_admin_transforma_pela_api(client_admin, db_session):
    _, emp = _cenario(db_session); db_session.commit()
    eid = emp.id

    r = client_admin.post(f"/empresas/{eid}/transformar-em-cliente")

    assert r.status_code == 200, r.text
    cid = r.json()["cliente_id"]
    assert db_session.get(Cliente, cid).cgc == CNPJ_FILIAL
    assert client_admin.get(f"/empresas/{eid}").status_code == 404
    acoes = {(h.tipo, h.acao) for h in db_session.query(CadastroHistorico).all()}
    assert ("empresa", "excluido") in acoes and ("cliente", "criado") in acoes


def test_comercial_nao_transforma(client_comercial, db_session):
    _, emp = _cenario(db_session); db_session.commit()
    r = client_comercial.post(f"/empresas/{emp.id}/transformar-em-cliente")
    assert r.status_code == 403
    assert db_session.get(Empresa, emp.id) is not None


def test_inexistente_404(client_admin):
    assert client_admin.post("/empresas/999/transformar-em-cliente").status_code == 404


def test_documento_em_cliente_409(client_admin, db_session):
    _, emp = _cenario(db_session)
    db_session.add(Cliente(nome="Duplicado", cgc=CNPJ_FILIAL)); db_session.commit()
    r = client_admin.post(f"/empresas/{emp.id}/transformar-em-cliente")
    assert r.status_code == 409
    assert "Duplicado" in r.json()["detail"]


@pytest.mark.parametrize("numero,compl,esperado", [
    ("10", "Sala 2", (10, "Sala 2")),
    ("S/N", None, (None, "Nº S/N")),
    ("12-A", "Galpao", (None, "Nº 12-A - Galpao")),
    (None, "Galpao", (None, "Galpao")),
])
def test_numero_texto_vai_para_o_complemento(db_session, numero, compl, esperado):
    _, emp = _cenario(db_session, numero=numero, complemento=compl)
    cli = es.transformar_em_cliente(db_session, emp)
    assert (cli.numero, cli.complemento) == esperado
