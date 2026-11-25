from app.models.funcao import Funcao
from app.models.usuario import Usuario
from app.models.usuario_cliente import UsuarioCliente
from app.models.setor import Setor
from app.models.categoria import Categoria
from app.models.marca import Marca
from app.models.grupo import Grupo
from app.models.equipamento import Equipamento
from app.models.cliente import Cliente
from app.models.empresa import Empresa
from app.models.funcionario import Funcionario
from app.models.equipamento_cliente import EquipamentoCliente
from app.models.historico_equipamento import HistoricoEquipamento
from app.models.fase import Fase
from app.models.log_os import LogOS
from app.models.ordem import Ordem
from app.models.tipo_calibragem import TipoCalibragem
from app.models.solicitacao import Solicitacao
from app.models.foto import Foto
from app.models.caixa import Caixa
from app.models.certificado_modelo import CertificadoModelo
from app.models.certificado_imagem import CertificadoImagem
from app.models.os_certificado import OSCertificado
from app.models.transferencia_equipamento import TransferenciaEquipamento
from app.models.certificado_avulso import CertificadoAvulso
from app.models.certificado_venda import CertificadoVenda
from app.models.certificado_geral import CertificadoGeral
from app.models.certificado_config import CertificadoConfig
from app.models.certificado_padrao import CertificadoPadrao
from app.models.instalacao_modulo import InstalacaoModulo
from app.models.log_integracao import LogIntegracao
from app.models.servico import Servico
from app.models.produto import Produto
from app.models.proposta import Proposta, PropostaItem, PropostaAparelho
from app.models.proposta_versao import PropostaVersao
from app.models.manutencao import Manutencao, ManutencaoServico, ManutencaoItem  # noqa: F401
from app.models.nota_fiscal import NotaFiscal
from app.models.cadastro_historico import CadastroHistorico
import app.models.historico_eventos  # noqa: F401,E402  registra o gancho do historico na Session

__all__ = [
    "Funcao", "Usuario", "UsuarioCliente", "Setor", "Categoria",
    "Marca", "Grupo", "Equipamento", "Cliente", "Empresa", "Funcionario",
    "EquipamentoCliente", "HistoricoEquipamento",
    "Fase", "LogOS", "Ordem", "TipoCalibragem", "Solicitacao", "Foto",
    "Caixa", "CertificadoModelo", "CertificadoImagem", "OSCertificado",
    "TransferenciaEquipamento", "CertificadoAvulso", "CertificadoVenda", "CertificadoGeral",
    "CertificadoConfig", "CertificadoPadrao",
    "InstalacaoModulo", "LogIntegracao",
    "Servico", "Produto", "Proposta", "PropostaItem", "PropostaAparelho", "PropostaVersao",
    "Manutencao", "ManutencaoServico", "ManutencaoItem",
    "NotaFiscal", "CadastroHistorico",
]
