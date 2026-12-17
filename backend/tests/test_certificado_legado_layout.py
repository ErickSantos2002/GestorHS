"""Certificado do sistema antigo remontado no visual novo: mesmo texto, layout novo."""
from pathlib import Path

from app.core import certificado_legado as cl
from app.core.certificado_legado_layout import cabecalho_do_modelo, extrair, montar

FIX = Path(__file__).parent / "fixtures" / "legado"
STATUS = (FIX / "status.html").read_text()
TABELA = (FIX / "tabela.html").read_text()


def test_extrai_o_cabecalho_do_caso_comum():
    d = extrair(STATUS)
    assert d is not None
    assert d.cliente == "TRANSPORTES EXEMPLO LTDA"
    assert d.cnpj == "11.222.333/0001-81"
    assert d.equipamento == "Bafômetros Passivos"
    assert (d.modelo, d.marca, d.serie) == ("HS PASS - IBLOW", "HS", "SERIE0001")
    assert (d.data_verificacao, d.data_venda) == ("28/05/2026", "22/03/2022")
    assert d.data_emissao == "28/05/2026"
    assert d.signatario == []


def test_extrai_as_secoes_do_caso_comum():
    d = extrair(STATUS)
    titulos = [s.titulo for s in d.secoes]
    assert titulos == ["Procedimento de calibração", "Padrão utilizado", "Resultados obtidos", "Notas"]
    padrao = d.secoes[1]
    assert padrao.blocos == [("p", ["RELATÓRIO TÉCNICO DE GARANTIA DE QUALIDADE"]),
                             ("p", ["AIR LIQUIDE - ALPHAGAZ CERTIFICADO 31.881"])]
    assert d.secoes[2].blocos == [("t", [["Status"], ["Aprovado"]])]
    notas = d.secoes[3].blocos[0][1]
    assert notas[0].startswith("O certificado de calibração corresponde")
    assert notas[-1] == "Este certificado tem validade de 01 (um) ano."


def test_extrai_a_variacao_com_tabela_e_signatario():
    d = extrair(TABELA)
    assert (d.cliente, d.cnpj, d.serie) == ("Logistica Modelo LTDA", "08.857.492/0001-48", "SERIE0002")
    assert d.modelo == "Bafômetro Mark X - Plus" and d.marca == "Alcovisor"
    assert [s.titulo for s in d.secoes][0] == "Condições ambientais"
    res = next(s for s in d.secoes if s.titulo == "Resultados obtidos")
    assert res.blocos[0][1][0] == ["Valor Verdadeiro (mg/l)", "Valor indicado no instrumento em teste (mg/l)", "Status"]
    assert res.blocos[0][1][1] == ["0,0 mg/L", "0,0 mg/L", ""]
    assert d.data_emissao == "19/04/2021"
    assert d.signatario == ["Fulano de Tal", "Certificate of competence - C4 Development"]


def test_html_sem_os_campos_obrigatorios_nao_e_extraido():
    assert extrair("<p>qualquer coisa</p>") is None
    assert extrair("") is None


def test_montar_preserva_o_texto_e_escapa():
    d = extrair(STATUS)
    d.cliente = "A & B <script>"
    html = montar(d)
    assert "A &amp; B &lt;script&gt;" in html
    assert "<script>" not in html
    assert "CERTIFICAÇÃO DE CALIBRAÇÃO" in html
    assert "AIR LIQUIDE - ALPHAGAZ CERTIFICADO 31.881" in html
    assert "Este certificado tem validade de 01 (um) ano." in html
    assert "Aprovado" in html
    assert "EPS-LAB" not in html          # sem modelo do aparelho, o codigo fica vazio
    assert "Revisão" not in html          # revisao e selos ISO sao do documento atual, nao do antigo
    assert "healthsafety.com.br/sistema/images" not in html


def test_celula_vazia_vira_travessao():
    html = montar(extrair(TABELA))
    assert "<td style=\"text-align:center\"></td>" in html
    assert "Fulano de Tal" in html


def test_assinatura_entra_quando_configurada(monkeypatch):
    monkeypatch.setattr(cl.settings, "ASSINATURA_LEGADO_DATA_URI", "data:image/png;base64,AAA")
    assert 'src="data:image/png;base64,AAA"' in cl.renderizar(STATUS)
    monkeypatch.setattr(cl.settings, "ASSINATURA_LEGADO_DATA_URI", "")
    sem = cl.renderizar(STATUS)
    assert "base64,AAA" not in sem
    assert "Responsável Técnico" in sem


def test_renderizar_cai_no_formato_antigo_quando_nao_le():
    antigo = '<p>Texto solto <img src="https://www.healthsafety.com.br/sistema/images/assinatura.png"></p>'
    saida = cl.renderizar(antigo)
    assert saida == cl.preparar_html(antigo)
    assert "Texto solto" in saida


def test_dono_com_cpf_e_data_torta_sao_preservados():
    html = (STATUS.replace("CNPJ:&nbsp;&nbsp;11.222.333/0001-81", "CPF: 123.456.789-09")
                  .replace("28/05/2026&nbsp; &nbsp;", "01/01/1&nbsp; &nbsp;", 1))
    d = extrair(html)
    assert (d.cnpj, d.cpf) == ("", "123.456.789-09")
    assert d.data_verificacao == "01/01/1"
    saida = montar(d)
    assert "CPF: 123.456.789-09" in saida and "CNPJ:" not in saida
    assert "01/01/1" in saida


def test_segue_as_secoes_do_certificado_atual_com_o_texto_antigo():
    html = montar(extrair(STATUS), codigo="EPS-LAB-002", titulo="Certificado de Calibração Iblow 10", ordem=9438)
    assert "<strong>EPS-LAB-002</strong>" in html
    assert "Título : Certificado de Calibração Iblow 10" in html
    titulos = ["1 - DADOS DO SOLICITANTE", "2 - INSTRUMENTO CALIBRADO", "3 - IDENTIFICAÇÃO DA CALIBRAÇÃO",
               "4 - CONDIÇÕES AMBIENTAIS", "5 - RESUMO DO MÉTODO DE CALIBRAÇÃO", "6 - COMENTÁRIOS",
               "7 - EQUIPAMENTOS AUXILIARES", "8 - PADRÕES UTILIZADOS NA CALIBRAÇÃO", "9 - RESULTADOS OBTIDOS"]
    pos = [html.index(t) for t in titulos]
    assert pos == sorted(pos)
    # o texto antigo vai para a secao equivalente
    assert html.index("A calibração foi realizada") > html.index("5 - RESUMO")
    assert html.index("O certificado de calibração corresponde") > html.index("6 - COMENTÁRIOS")
    assert html.index("AIR LIQUIDE") > html.index("8 - PADRÕES")
    assert "Ordem Serviço: 9438" in html
    assert "Data de calibração: 28/05/2026" in html
    # nada do texto fixo do modelo atual que o antigo nao dizia
    for fixo in ("Walbert", "FLX-ASS-001", "APROVADO", "Etanol em Nitrogênio", "Termos de Garantia"):
        assert fixo not in html
    # duas paginas, como o modelo atual
    assert html.count('page-break-after: always') == 1
    assert "Página : 1 de 2" in html and "Página : 2 de 2" in html


def test_cabecalho_do_modelo():
    texto = ('<td><strong>EPS-LAB-001</strong></td><td><strong>T&iacute;tulo : Certificado de '
             'Calibra&ccedil;&atilde;o Phoebus</strong></td>')
    assert cabecalho_do_modelo(texto) == ("EPS-LAB-001", "Certificado de Calibração Phoebus")
    assert cabecalho_do_modelo(None) == ("", "")
    assert cabecalho_do_modelo("<p>sem nada</p>") == ("", "")
