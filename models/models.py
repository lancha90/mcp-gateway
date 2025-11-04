from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator

# ============================================================================
# MODELOS PYDANTIC PARA VALIDACIÓN DE CONFIGURACIÓN
# ============================================================================

class AuthConfig(BaseModel):
    """Configuración de autenticación para backends"""
    type: str = Field(..., description="Tipo de autenticación: bearer, api_key, basic, oauth2")
    token: Optional[str] = None
    api_key: Optional[str] = None
    header_name: Optional[str] = "X-API-Key"
    username: Optional[str] = None
    password: Optional[str] = None


class RateLimitConfig(BaseModel):
    """Configuración de rate limiting"""
    requests_per_minute: int = 100


class AccessConfig(BaseModel):
    """Configuración de control de acceso"""
    teams: List[str] = Field(default_factory=list)
    rate_limit: Optional[RateLimitConfig] = None


class ConversionConfig(BaseModel):
    """Configuración de conversión OpenAPI a MCP"""
    exclude_paths: List[str] = Field(default_factory=list)
    include_methods: List[str] = Field(default_factory=lambda: ["GET", "POST", "PUT", "DELETE", "PATCH"])


class BackendConfig(BaseModel):
    """Configuración del backend de la API"""
    base_url: str
    timeout: int = 30
    auth: Optional[AuthConfig] = None


class OpenAPIConfig(BaseModel):
    """Configuración de la especificación OpenAPI"""
    path: Optional[str] = None
    url: Optional[str] = None

    @field_validator('path', 'url')
    def validate_source(cls, v, values):
        """Valida que se proporcione path o url"""
        if not v and not values.get('path') and not values.get('url'):
            raise ValueError("Debe proporcionar 'path' o 'url' para la especificación OpenAPI")
        return v


class APIConfig(BaseModel):
    """Configuración de una API"""
    name: str
    display_name: str
    enabled: bool = True
    openapi: OpenAPIConfig
    backend: BackendConfig
    access: AccessConfig = Field(default_factory=AccessConfig)
    conversion: ConversionConfig = Field(default_factory=ConversionConfig)
    description: Optional[str] = None


class TeamConfig(BaseModel):
    """Configuración de un equipo"""
    name: str
    api_key: str
    allowed_apis: List[str]
    description: Optional[str] = None


class ObservabilityConfig(BaseModel):
    """Configuración de observabilidad"""
    prometheus: Dict[str, Any] = Field(default_factory=lambda: {"enabled": True, "port": 9090})
    logging: Dict[str, str] = Field(default_factory=lambda: {"level": "INFO", "format": "json"})


class GatewayConfig(BaseModel):
    """Configuración principal del gateway"""
    name: str = "FastMCP Enterprise Gateway"
    host: str = "0.0.0.0"
    port: int = 4000
    log_level: str = "INFO"
    master_key: str
    require_auth: bool = True

class UserConfig(BaseModel):
    username: str
    password_hash: str
    role: str
    email: str

class AuthSecretConfig(BaseModel):
    """Configuración principal del gateway"""
    session_secret: str
    token_expiry_hours: int = 24

class UIConfig(BaseModel):
    """Configuración principal del gateway"""
    theme: str = "dark"
    company_name: str
    logo_url: str = "/static/img/logo.svg"
    items_per_page: int = 20


class WebAdminConfig(BaseModel):
    """Configuración principal del gateway"""
    host: str = "0.0.0.0"
    port: int = 8080
    enabled: bool = True
    users: List[UserConfig] = Field(default_factory=list)
    auth: AuthSecretConfig = Field(default_factory=AuthSecretConfig)
    ui: UIConfig = Field(default_factory=UIConfig)

class Config(BaseModel):
    """Configuración completa del sistema"""
    gateway: GatewayConfig
    web_admin: WebAdminConfig
    apis: List[APIConfig]
    teams: List[TeamConfig] = Field(default_factory=list)
    observability: ObservabilityConfig = Field(default_factory=ObservabilityConfig)

