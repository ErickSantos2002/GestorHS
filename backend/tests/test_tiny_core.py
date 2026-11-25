from types import SimpleNamespace

from app.core import tiny


def _empresa(**kw):
    base = dict(id=1, nome="ACME Filial Norte", cgc="36312056000552", cpf=None,
                insc_est="123456", endereco="BR 101", numero="S/N", complemento="KM 196",
                bairro="Zona Rural", municipio="Joao Neiva", estado="ES", cep="29680000",
                email="f@acme.com", telefone="2733330000")
    base.update(kw)
    return SimpleNamespace(**base)


def test_montar_contato_mapeia_os_campos():
    c = tiny.montar_contato(_empresa())
    assert c == {
        "nome": "ACME Filial Norte", "cpf_cnpj": "36312056000552", "tipo_pessoa": "J",
        "ie": "123456", "endereco": "BR 101", "numero": "S/N", "complemento": "KM 196",
        "bairro": "Zona Rural", "cidade": "Joao Neiva", "uf": "ES", "cep": "29680000",
        "email": "f@acme.com", "fone": "2733330000",
    }


def test_montar_contato_corta_o_nome_em_50():
    nome = "A" * 80
    assert tiny.montar_contato(_empresa(nome=nome))["nome"] == "A" * 50


def test_montar_contato_deixa_campo_vazio_de_fora():
    c = tiny.montar_contato(_empresa(insc_est=None, bairro="", email="   "))
    assert "ie" not in c and "bairro" not in c and "email" not in c


def test_montar_contato_cpf_vira_pessoa_fisica():
    c = tiny.montar_contato(_empresa(cgc=None, cpf="12345678909"))
    assert c["cpf_cnpj"] == "12345678909" and c["tipo_pessoa"] == "F"


def test_contato_para_criar_marca_como_cliente():
    # Sem tipos_contato o Tiny cria o contato como "Outro" (verificado em 16/09/2026).
    c = tiny.contato_para_criar(_empresa())
    assert c["sequencia"] == 1 and c["situacao"] == "A"
    assert c["tipos_contato"] == [{"tipo": "Cliente"}]
    assert "id" not in c and "codigo" not in c


def test_contato_para_alterar_preserva_o_que_e_do_tiny():
    # `contato.alterar.php` apaga o que nao for enviado: o que veio do Tiny volta inteiro.
    atual = {
        "id": "610661344", "codigo": "12527", "nome": "NOME ANTIGO", "cidade": "Cidade Velha",
        "tipos_contato": [{"tipo": "Cliente"}, {"tipo": "Fornecedor"}],
        "fantasia": "Apelido", "email_nfe": "nfe@acme.com", "obs": "cliente antigo",
        "pessoas_contato": [{"nome": "Maria"}], "nome_vendedor": "Joao",
    }
    c = tiny.contato_para_alterar(_empresa(), atual)
    assert c["id"] == "610661344"
    assert c["sequencia"] == 1 and c["situacao"] == "A"
    assert c["nome"] == "ACME Filial Norte" and c["cidade"] == "Joao Neiva"
    assert c["codigo"] == "12527"
    assert c["tipos_contato"] == [{"tipo": "Cliente"}, {"tipo": "Fornecedor"}]
    assert c["fantasia"] == "Apelido" and c["email_nfe"] == "nfe@acme.com"
    assert c["obs"] == "cliente antigo" and c["pessoas_contato"] == [{"nome": "Maria"}]
    assert c["nome_vendedor"] == "Joao"


def test_contato_para_alterar_nao_acrescenta_tipos():
    c = tiny.contato_para_alterar(_empresa(), {"id": "1", "tipos_contato": [{"tipo": "Outro"}]})
    assert c["tipos_contato"] == [{"tipo": "Outro"}]


def test_contato_para_alterar_preserva_a_situacao_do_tiny():
    """Forcar "A" reativava no Tiny o contato que alguem inativou de la."""
    c = tiny.contato_para_alterar(_empresa(), {"id": "1", "situacao": "I"})
    assert c["situacao"] == "I"


def test_contato_para_alterar_sem_situacao_no_tiny_assume_ativo():
    assert tiny.contato_para_alterar(_empresa(), {"id": "1"})["situacao"] == "A"


def test_situacao_alteravel_aceita_ativo_inativo_e_excluido():
    for s in ("A", "I", "E", None, ""):
        assert tiny.motivo_para_nao_alterar({"id": "1", "situacao": s}) is None


def test_contato_bloqueado_no_tiny_nao_e_alterado():
    """O alterar.php recusa "B" (innovasul, 25/11/2026): devolver o valor do
    Tiny quebrava a edicao para sempre; trocar por "A"/"I" desbloquearia la."""
    motivo = tiny.motivo_para_nao_alterar({"id": "1", "situacao": "B"})
    assert motivo is not None and "bloqueado" in motivo


def test_situacao_desconhecida_no_tiny_nao_e_alterada():
    motivo = tiny.motivo_para_nao_alterar({"id": "1", "situacao": "X"})
    assert motivo is not None and "X" in motivo


def test_contato_para_criar_nasce_ativo():
    assert tiny.contato_para_criar(_empresa())["situacao"] == "A"


def test_contato_para_alterar_sem_tipos_no_tiny_nao_inventa():
    assert "tipos_contato" not in tiny.contato_para_alterar(_empresa(), {"id": "1"})


def test_ler_resposta_sucesso_de_inclusao():
    r = tiny.ler_resposta({"retorno": {"status_processamento": "3", "status": "OK",
                                       "registros": [{"registro": {"sequencia": "1", "status": "OK", "id": 610661344}}]}})
    assert r.ok and r.id == 610661344 and r.codigo_erro is None


def test_ler_resposta_sucesso_de_pesquisa():
    r = tiny.ler_resposta({"retorno": {"status": "OK", "contatos": [
        {"contato": {"id": "565052083", "nome": "SUMA BRASIL"}}]}})
    assert r.ok and r.id == 565052083


def test_ler_resposta_devolve_o_documento_do_contato():
    """Sem o documento nao da para saber se o contato achado e' mesmo o desta
    empresa: a base tem 7 cadastros na mesma raiz de CNPJ."""
    pesquisa = tiny.ler_resposta({"retorno": {"status": "OK", "contatos": [
        {"contato": {"id": "565052083", "nome": "SUMA", "cpf_cnpj": "16.565.111/0020-48"}}]}})
    assert pesquisa.documento == "16.565.111/0020-48"
    obter = tiny.ler_resposta({"retorno": {"status": "OK", "contato": {
        "id": "610661344", "cpf_cnpj": "80228885001000"}}})
    assert obter.documento == "80228885001000"


def test_ler_resposta_sem_documento_fica_none():
    r = tiny.ler_resposta({"retorno": {"status": "OK", "contatos": [
        {"contato": {"id": "1", "nome": "Sem doc"}}]}})
    assert r.ok and r.documento is None


def test_ler_resposta_sucesso_de_obter():
    r = tiny.ler_resposta({"retorno": {"status": "OK", "contato": {
        "id": "610661344", "codigo": "12527"}}})
    assert r.ok and r.id == 610661344


def test_ler_resposta_nao_encontrado():
    r = tiny.ler_resposta({"retorno": {"status": "Erro", "codigo_erro": "20",
                                       "erros": [{"erro": "A consulta não retornou registros"}]}})
    assert not r.ok and r.nao_encontrado and r.codigo_erro == 20
    assert not r.deve_tentar_de_novo


def test_ler_resposta_duplicidade_e_validacao():
    dup = tiny.ler_resposta({"retorno": {"status": "Erro", "codigo_erro": "30",
                                         "erros": [{"erro": "Erro de Duplicidade de Registro"}]}})
    assert dup.duplicidade and not dup.ok
    val = tiny.ler_resposta({"retorno": {"status": "Erro", "codigo_erro": "31",
                                         "erros": [{"erro": "Cidade não encontrada"}]}})
    assert not val.ok and val.codigo_erro == 31 and "Cidade" in val.mensagem


def test_ler_resposta_limite_pede_nova_tentativa():
    for codigo in (6, 11):
        r = tiny.ler_resposta({"retorno": {"status": "Erro", "codigo_erro": str(codigo),
                                           "erros": [{"erro": "API bloqueada momentaneamente"}]}})
        assert r.deve_tentar_de_novo and not r.ok


def test_ler_resposta_erro_no_registro():
    # status_processamento 2: a requisicao passou, o registro nao.
    r = tiny.ler_resposta({"retorno": {"status_processamento": "2", "status": "OK", "registros": [
        {"registro": {"sequencia": "1", "status": "Erro", "erros": [{"erro": "Nome é obrigatório"}]}}]}})
    assert not r.ok and "Nome" in r.mensagem


def test_ler_resposta_corpo_estranho_nao_explode():
    r = tiny.ler_resposta({"qualquer": "coisa"})
    assert not r.ok and r.id is None and r.mensagem


def test_model_empresa_nasce_sem_estado_do_tiny(db_session):
    from app.models import Empresa
    e = Empresa(nome="Filial", cgc="36312056000552")
    db_session.add(e); db_session.commit(); db_session.refresh(e)
    assert e.tiny_id is None and e.tiny_status is None
    assert e.tiny_erro is None and e.tiny_em is None


def test_empresa_out_expoe_o_estado_do_tiny(db_session):
    from datetime import datetime, timezone
    from app.core.empresa_servico import saida_empresa
    from app.models import Empresa
    e = Empresa(nome="Filial", cgc="36312056000552", tiny_id=610661344,
                tiny_status="erro", tiny_erro="Cidade não encontrada",
                tiny_em=datetime(2026, 9, 16, 12, 0, tzinfo=timezone.utc))
    db_session.add(e); db_session.commit(); db_session.refresh(e)
    saida = saida_empresa(e)
    assert saida.tiny_id == 610661344 and saida.tiny_status == "erro"
    assert saida.tiny_erro == "Cidade não encontrada" and saida.tiny_em is not None


def _cliente(**kw):
    """Cliente do legado: `numero` inteiro, `telefones` (plural), complemento "-"."""
    base = dict(id=692, nome="IMETAME METALMECANICA LTDA", cgc="31790710000196", cpf=None,
                insc_est=None, endereco="RODOVIA DEMOCRITO MOREIRA", numero=643, complemento="-",
                bairro="FATIMA", municipio="ARACRUZ", estado="ES", cep="29192243",
                email="gmoscon@imetame.com.br", telefones="27 99619-1347")
    base.update(kw)
    return SimpleNamespace(**base)


def test_contato_do_cliente_traduz_o_legado():
    c = tiny.contato_cliente_para_criar(_cliente())
    assert c["numero"] == "643"                       # BigInteger vira texto
    assert c["fone"] == "27 99619-1347"               # `telefones` -> `fone`
    assert "complemento" not in c                     # "-" e' vazio
    assert c["cpf_cnpj"] == "31790710000196" and c["tipo_pessoa"] == "J"
    assert c["tipos_contato"] == [{"tipo": "Cliente"}] and c["situacao"] == "A"
    assert c["sequencia"] == 1
    assert "ie" not in c                              # sem IE no cadastro


def test_contato_do_cliente_complemento_so_de_tracos_e_espacos_sai():
    for lixo in ("-", " - ", "--", "  "):
        assert "complemento" not in tiny.contato_cliente_para_criar(_cliente(complemento=lixo))
    assert tiny.contato_cliente_para_criar(_cliente(complemento="Galpao 2"))["complemento"] == "Galpao 2"


def test_contato_do_cliente_sem_numero():
    assert "numero" not in tiny.contato_cliente_para_criar(_cliente(numero=None))


def test_contato_do_cliente_pessoa_fisica():
    c = tiny.contato_cliente_para_criar(_cliente(cgc=None, cpf="52998224725"))
    assert c["cpf_cnpj"] == "52998224725" and c["tipo_pessoa"] == "F"


def test_contato_do_cliente_corta_o_nome_em_50():
    assert tiny.contato_cliente_para_criar(_cliente(nome="B" * 90))["nome"] == "B" * 50


def test_contato_do_cliente_nunca_leva_id_nem_codigo():
    c = tiny.contato_cliente_para_criar(_cliente())
    assert "id" not in c and "codigo" not in c


def test_ler_resposta_recusa_por_registro_traz_codigo_e_mensagem():
    """Resposta real de 23/09/2026 (cliente 1776): na inclusao o Tiny poe o erro
    DENTRO do registro, com o `status` de cima tambem "Erro". Lendo so o nivel de
    cima, a tela mostrava "erro sem descricao" no lugar do motivo."""
    corpo = {"retorno": {"status_processamento": "2", "status": "Erro", "registros": [
        {"registro": {"sequencia": "1", "status": "Erro", "codigo_erro": "31",
                      "erros": [{"erro": "O nome municipio não foi localizado na lista de cidade"}]}}]}}
    r = tiny.ler_resposta(corpo)
    assert not r.ok
    assert r.codigo_erro == 31
    assert r.mensagem == "O nome municipio não foi localizado na lista de cidade"


def test_ler_resposta_duplicidade_por_registro_e_reconhecida():
    """O codigo 30 tambem vem no registro: sem le-lo, `duplicidade` nunca era
    verdadeira e a rede de seguranca (pesquisar de novo e adotar) nao rodava."""
    corpo = {"retorno": {"status": "Erro", "registros": [
        {"registro": {"status": "Erro", "codigo_erro": "30", "erros": [{"erro": "Registro em duplicidade"}]}}]}}
    assert tiny.ler_resposta(corpo).duplicidade
