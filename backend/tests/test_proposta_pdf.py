def test_montar_html_tem_titulo_tecnica(db_session):
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta, PropostaItem
    cli = Cliente(nome="ACME", cgc="08857492000148")
    db_session.add(cli); db_session.flush()
    p = Proposta(numero=7, cliente=cli.id)
    p.itens.append(PropostaItem(descricao="Calibracao", quantidade=1, preco_un=395, total=395))
    db_session.add(p); db_session.flush()
    html = proposta_pdf.montar_html(p, cli)
    assert "Proposta Técnica" in html
    assert "ACME" in html
    assert "395" in html


def test_montar_html_documento_formatado_e_contato():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta, PropostaItem

    cli = Cliente(
        nome="ACME LTDA",
        cgc="08857492000148",
        endereco="Rua Teste, 100",
        municipio="Recife",
        estado="PE",
        email="contato@acme.com",
        celular="81999998888",
    )
    p = Proposta(
        id=1,
        numero=99,
        contato="Fulano de Tal",
        itens=[],
    )
    p.itens.append(PropostaItem(descricao="Servico X", quantidade=2, unidade="un", preco_un=100, total=200))

    html = proposta_pdf.montar_html(p, cli)

    assert "08.857.492/0001-48" in html
    assert "Recife - PE" in html
    assert "Fulano de Tal" in html
    assert "Servico X" in html or "Servi&ccedil;o X" in html


def test_montar_html_cliente_override_substitui_display():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    cli = Cliente(nome="ACME", cgc="08857492000148")
    p = Proposta(id=2, numero=100, cliente_override={"nome": "ACME FILIAL SP"})

    html = proposta_pdf.montar_html(p, cli)

    assert "ACME FILIAL SP" in html


def test_montar_html_endereco_entrega_texto_livre():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    cli = Cliente(nome="ACME", cgc="08857492000148")
    p = Proposta(
        id=3,
        numero=101,
        endereco_entrega_diferente=True,
        endereco_entrega={"texto": "Rua Teste 123, Recife-PE"},
    )

    html = proposta_pdf.montar_html(p, cli)

    assert "Rua Teste 123" in html
    assert "Recife-PE" in html
    assert "Endereço de Entrega" in html


def test_montar_html_endereco_entrega_documento_formatado():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    cli = Cliente(nome="ACME", cgc="08857492000148")
    p = Proposta(
        id=4,
        numero=102,
        endereco_entrega_diferente=True,
        endereco_entrega={
            "rua": "Rua Destino",
            "municipio": "Recife",
            "estado": "PE",
            "documento": "36312056000552",
        },
    )

    html = proposta_pdf.montar_html(p, cli)

    assert "36.312.056/0005-52" in html
    assert "36312056000552" not in html


def test_montar_html_mostra_cep_do_cadastro_na_linha_de_cidade():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    cli = Cliente(nome="ACME", cgc="08857492000148", municipio="Recife",
                  estado="PE", cep="50030230")
    p = Proposta(id=1, numero=101)

    html = proposta_pdf.montar_html(p, cli)

    assert "Recife - PE — CEP: 50030-230" in html


def test_montar_html_usa_o_cep_do_override_quando_houver():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    cli = Cliente(nome="ACME", municipio="Recife", estado="PE", cep="50030230")
    p = Proposta(id=2, numero=102, cliente_override={"cep": "01310100"})

    html = proposta_pdf.montar_html(p, cli)

    assert "CEP: 01310-100" in html
    assert "50030-230" not in html


def test_montar_html_sem_cep_nenhum_nao_emite_a_parte_de_cep():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    cli = Cliente(nome="ACME", municipio="Recife", estado="PE", cep=None)
    p = Proposta(id=3, numero=103)

    html = proposta_pdf.montar_html(p, cli)

    assert "CEP:" not in html
    assert "Recife - PE" in html


def test_montar_html_override_so_municipio_mantem_estado_do_cadastro():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    # cadastro Recife/PE (o remetente do letreiro do PDF tambem e Recife/PE,
    # entao a asserção-chave e a combinacao completa, nao so a presenca da UF)
    cli = Cliente(nome="ACME", municipio="Recife", estado="PE")
    p = Proposta(id=10, numero=110, cliente_override={"municipio": "Olinda"})

    html = proposta_pdf.montar_html(p, cli)

    assert "Olinda - PE" in html
    assert "Olinda - SP" not in html


def test_montar_html_override_so_estado_mantem_municipio_do_cadastro():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    cli = Cliente(nome="ACME", municipio="Recife", estado="PE")
    p = Proposta(id=11, numero=111, cliente_override={"estado": "SP"})

    html = proposta_pdf.montar_html(p, cli)

    assert "Recife - SP" in html


def test_montar_html_override_municipio_e_estado_substitui_os_dois():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    cli = Cliente(nome="ACME", municipio="Recife", estado="PE")
    p = Proposta(
        id=12, numero=112,
        cliente_override={"municipio": "Olinda", "estado": "SP"},
    )

    html = proposta_pdf.montar_html(p, cli)

    assert "Olinda - SP" in html
    assert "Olinda - PE" not in html
    assert "Recife - SP" not in html


def test_montar_html_endereco_entrega_cep_formatado():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    cli = Cliente(nome="ACME", cgc="08857492000148")
    p = Proposta(
        id=13,
        numero=113,
        endereco_entrega_diferente=True,
        endereco_entrega={
            "rua": "Rua Destino",
            "municipio": "Recife",
            "estado": "PE",
            "cep": "50030230",
        },
    )

    html = proposta_pdf.montar_html(p, cli)

    assert "CEP: 50030-230" in html
    assert "CEP: 50030230" not in html


def test_montar_html_usa_a_copia_congelada_e_ignora_o_cadastro_atual():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta

    cli = Cliente(nome="NOME NOVO DO CADASTRO", cgc="08857492000148", municipio="Olinda", estado="PE")
    p = Proposta(id=3, numero=101, contato="Maria", destinatario={
        "tipo": "empresa", "id": 9, "nome": "Filial Congelada", "documento": "36312056000552",
        "cep": "29680000", "endereco": "BR 101", "numero": "S/N", "complemento": "KM 196",
        "bairro": "Zona Rural", "municipio": "Joao Neiva", "estado": "ES",
        "email": "f@acme.com", "telefone": "2733330000", "matriz_id": 5, "matriz_nome": "ACME",
    })
    html = proposta_pdf.montar_html(p, cli)
    assert "Filial Congelada" in html
    assert "NOME NOVO DO CADASTRO" not in html
    assert "36.312.056/0005-52" in html
    assert "BR 101, S/N KM 196 - Zona Rural" in html
    assert "Joao Neiva - ES" in html
    assert "2733330000" in html and "f@acme.com" in html


def test_montar_html_contato_legado_do_override_continua_valendo():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta
    cli = Cliente(nome="ACME", cgc="08857492000148")
    p = Proposta(id=4, numero=102, contato="", cliente_override={"contato": "Tatiane"})
    assert "Tatiane" in proposta_pdf.montar_html(p, cli)


def test_montar_html_contato_da_coluna_vence_o_do_override():
    from app.core import proposta_pdf
    from app.models import Cliente, Proposta
    cli = Cliente(nome="ACME", cgc="08857492000148")
    p = Proposta(id=5, numero=103, contato="Joana", cliente_override={"contato": "Tatiane"})
    html = proposta_pdf.montar_html(p, cli)
    assert "Joana" in html and "Tatiane" not in html


def test_sanitizar_html_troca_nbsp_isolado_por_espaco_quebravel():
    # Texto colado no editor chega com &nbsp; em todo espaco: a linha vira uma
    # "palavra" so e estoura a borda do PDF (proposta 426, out/2026).
    from app.core.proposta_pdf import _sanitizar_html
    html = "<p>14.01&nbsp;–&nbsp;Lubrificação, limpeza</p>"
    assert _sanitizar_html(html) == "<p>14.01 – Lubrificação, limpeza</p>"


def test_sanitizar_html_preserva_sequencia_de_nbsp():
    # Dois ou mais seguidos sao espacamento intencional (recuo): ficam.
    from app.core.proposta_pdf import _sanitizar_html
    html = "<p>a&nbsp;&nbsp;&nbsp;b</p>"
    assert _sanitizar_html(html) == html


def test_sanitizar_html_nbsp_nao_abre_brecha_para_handler():
    # A troca de &nbsp; por espaco nao pode reconstruir um on*= depois do filtro.
    from app.core.proposta_pdf import _sanitizar_html
    saida = _sanitizar_html('<p&nbsp;onmouseover=alert(1)>x</p><a&nbsp;onclick="y">z</a>')
    assert "onmouseover" not in saida and "onclick" not in saida


# ── Faturamento em outro CNPJ ──

_FAT_B = {
    "tipo": "cliente", "id": 7, "nome": "MATRIZ FATURA S/A", "documento": "36312056000552",
    "cep": "29680000", "endereco": "BR 101", "numero": "S/N", "complemento": "KM 196",
    "bairro": "Zona Rural", "municipio": "Joao Neiva", "estado": "ES",
    "email": "fat@b.com", "telefone": "2733330000", "inscricao_estadual": "123456789",
}


def _cli_a():
    from app.models import Cliente
    return Cliente(nome="ACME LTDA", cgc="08857492000148", endereco="Rua Teste, 100",
                   municipio="Recife", estado="PE", email="c@acme.com",
                   celular="81999998888", cep="50030230")


def test_pdf_com_faturamento_tem_coluna_e_frase():
    from app.core import proposta_pdf
    from app.models import Proposta

    p = Proposta(id=1, numero=99, itens=[], faturamento=_FAT_B)
    html = proposta_pdf.montar_html(p, _cli_a())

    assert ">Cadastro dos equipamentos<" in html
    assert "Somente para referência — não recebe a nota fiscal nem o envio." in html
    assert "Cliente (equipamentos)" not in html
    assert ">Faturamento<" in html
    assert "36.312.056/0005-52" in html
    assert "Insc. estadual: 123456789" in html
    assert (
        "Os equipamentos desta proposta estão cadastrados em nosso sistema em nome de "
        "<strong>ACME LTDA</strong> (CNPJ 08.857.492/0001-48). Esses dados servem apenas "
        "para identificar os aparelhos: <strong>nenhuma nota fiscal será emitida nem "
        "enviada para esse cadastro</strong>. O faturamento será emitido em nome de "
        "<strong>MATRIZ FATURA S/A</strong> (CNPJ 36.312.056/0005-52)."
    ) in html
    assert "Endereço do Cliente" not in html


def test_pdf_com_faturamento_e_entrega_tres_colunas():
    from app.core import proposta_pdf
    from app.models import Proposta

    p = Proposta(id=2, numero=98, itens=[], faturamento=_FAT_B,
                 endereco_entrega_diferente=True,
                 endereco_entrega={"rua": "Rua Destino", "municipio": "Olinda", "estado": "PE"})
    html = proposta_pdf.montar_html(p, _cli_a())

    corpo = html.split("<body", 1)[1]
    assert corpo.count('class="ec-cell"') == 3
    assert "width:33%" in html.replace(" ", "")
    assert "Endereço de Entrega" in html


def test_pdf_frase_cpf_e_sem_documento():
    from app.core.proposta_pdf import _frase_faturamento

    f = _frase_faturamento({"nome": "Joao", "documento": "52998224725"},
                           {"nome": "Maria <b>", "documento": None})
    assert "<strong>Joao</strong> (CPF 529.982.247-25)" in f
    assert "<strong>Maria &lt;b&gt;</strong>." in f
    assert "Maria &lt;b&gt; (" not in f and "</strong> ()" not in f


def test_pdf_sem_faturamento_identico():
    import json
    from pathlib import Path
    from app.core import proposta_pdf
    from app.models import Proposta

    esperado = json.loads(
        (Path(__file__).parent / "fixtures" / "proposta_pdf_sem_faturamento.json").read_text(encoding="utf-8")
    )
    sem = Proposta(id=1, numero=99, contato="Fulano", itens=[])
    com = Proposta(id=2, numero=98, contato="Fulano", itens=[], endereco_entrega_diferente=True,
                   endereco_entrega={"destinatario": "Galpao", "rua": "Rua Destino", "numero": "5",
                                     "municipio": "Olinda", "estado": "PE", "documento": "36312056000552"})
    assert proposta_pdf.montar_html(sem, _cli_a()) == esperado["sem_entrega"]
    assert proposta_pdf.montar_html(com, _cli_a()) == esperado["com_entrega"]
