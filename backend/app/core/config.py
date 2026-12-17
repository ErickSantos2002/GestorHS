from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    UPLOAD_DIR: str = "uploads"
    # Onde os scripts gravam o CSV de pendencias. Vazio = `{UPLOAD_DIR}/relatorios`,
    # ou seja, o volume persistente que ja existe nos dois ambientes. So preencha para
    # tirar o relatorio de la — nao e preciso configurar no deploy.
    RELATORIOS_DIR: str = ""
    # Worker diario do GrowthHS (janela dos 50 dias). Nasce DESLIGADO: a maquina de
    # desenvolvimento aponta para o banco de producao com a chave real, entao ligar
    # e' decisao explicita de quem faz o deploy. Horario no fuso de Sao Paulo.
    JOB_VENCENDO_ATIVO: bool = False
    JOB_VENCENDO_HORA: int = 8
    # Worker de reenvio do Tiny: varre as Empresas paradas em `pendente`. Nasce
    # DESLIGADO pelo mesmo motivo acima, agravado por o Tiny nao ter ambiente de
    # teste. O limite por volta e' o teto de chamadas: cada empresa gasta duas e a
    # conta permite 20 por minuto. Ver app/tarefas/tiny_pendentes.py.
    JOB_TINY_ATIVO: bool = False
    JOB_TINY_INTERVALO_MIN: int = 10
    JOB_TINY_LIMITE: int = 20
    # Integracao com o TaskHS (espelhar OS como cards). Vazio = desligada.
    TASKHS_BASE_URL: str = ""   # ex.: "https://taskhs.exemplo/api" (sem barra final)
    TASKHS_API_KEY: str = ""    # header X-API-Key
    # Base publica do backend para o link de download do certificado no card do TaskHS.
    # Vazio = card sai sem link. Sem barra final. Ex.: "https://api.gestorhs..." / "http://localhost:8001"
    CERT_PUBLIC_BASE_URL: str = ""
    # Data URI (png em base64) da assinatura dos certificados legados; vazio = a <img> e removida.
    ASSINATURA_LEGADO_DATA_URI: str = ""
    # Integracao GrowthHS (CRM). Vazio = desligada (mesmo gating do TaskHS).
    HSGROWTH_BASE_URL: str = ""   # raiz do backend, SEM /api/v1
    HSGROWTH_API_KEY: str = ""    # header X-API-Key
    HSGROWTH_BOARD_SERVICOS: int = 1
    HSGROWTH_BOARD_COBRANCA: int = 2
    # Integracao com o Tiny ERP (API v2, token simples). Vazio = desligada, mesmo
    # gating do TaskHS/GrowthHS: nenhuma Empresa e' enviada e nada e' marcado.
    # O token vale para a empresa inteira no Tiny e cria contato DE VERDADE la —
    # nao existe ambiente de teste do lado deles.
    TINY_TOKEN: str = ""
    TINY_BASE_URL: str = "https://api.tiny.com.br/api2"   # sem barra final
    # Integracao INBOUND do GrowthHS (mover caixa Pos-Vendas -> Financeiro).
    # Vazio = desligada. Nao expira; revoga trocando o valor. Header X-API-Key.
    GROWTHHS_INBOUND_API_KEY: str = ""
    # Integracao INBOUND do TaskHS (card na lista do Financeiro -> caixa 6 -> 10).
    # Vazio = desligada (503). Chave PROPRIA, nao a do GrowthHS: um vazamento
    # derruba uma integracao, nao duas, e a rotacao fica independente.
    TASKHS_INBOUND_API_KEY: str = ""
    # Chave publica (PEM Ed25519) do HS.OS para validar o token de agente do Guardi
    # (GET /agente/chave-publica de la). Vazia = todo token de agente leva 401.
    HSOS_AGENTE_CHAVE_PUBLICA: str = ""
    # SSO Microsoft (Entra ID). Vazio = desligado (mesmo gating por env do
    # TaskHS/GrowthHS): o botão some da tela de login e GET /auth/microsoft
    # responde 503. App Registration próprio do GestorHS, single tenant.
    MS_CLIENT_ID: str = ""
    MS_TENANT_ID: str = ""
    MS_CLIENT_SECRET: str = ""
    MS_REDIRECT_URI: str = ""
    # Base do front para onde o callback redireciona. Sem barra final.
    FRONTEND_URL: str = ""
    # Origens permitidas pelo CORS (front em dev). Sobrescreva via env (JSON ou CSV).
    BACKEND_CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
    ]
    # Id de catalogo do "Modulo de Calibracao do Bafometro Automatizado PHOEBUS".
    # Fonte unica; tambem usada como default do script de carga (Task 3).
    EQUIPAMENTO_MODULO_ID: int = 47
    # "Modulo de Calibracao para EBS": segue as regras do Modulo PHOEBUS (dez/2026).
    EQUIPAMENTO_MODULO_EBS_ID: int = 49
    # Ids de catalogo dos hospedeiros (nao calibram) e do estoque interno.
    EQUIPAMENTO_PHOEBUS_ID: int = 36
    EQUIPAMENTO_EBS_ID: int = 37
    CLIENTE_ESTOQUE_HS_ID: int = 2
    # Consulta publica de certificados: consultas por IP numa janela (minutos).
    CONSULTA_LIMITE: int = 30
    CONSULTA_JANELA_MIN: int = 10
    # Downloads publicos de certificado: por IP numa janela (minutos).
    DOWNLOAD_LIMITE: int = 60
    DOWNLOAD_JANELA_MIN: int = 10

    @field_validator("FRONTEND_URL")
    @classmethod
    def _sem_barra_final(cls, v: str) -> str:
        """Um typo com barra no fim (ex.: no Easypanel) faria o callback
        redirecionar para "//login" — o rstrip evita isso de forma silenciosa.
        Não se aplica ao MS_REDIRECT_URI: ali é URL exata cadastrada no
        Azure, então alterar o valor quebraria a comparação com o portal."""
        return v.rstrip("/")

    @property
    def sso_ativo(self) -> bool:
        """As cinco preenchidas. FRONTEND_URL entra porque sem ela o callback
        não tem para onde redirecionar — SSO 'meio configurado' seria pior que
        desligado."""
        return all(
            [
                self.MS_CLIENT_ID,
                self.MS_TENANT_ID,
                self.MS_CLIENT_SECRET,
                self.MS_REDIRECT_URI,
                self.FRONTEND_URL,
            ]
        )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
