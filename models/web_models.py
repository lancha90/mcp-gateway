"""
Modelos de datos para la API web del FastMCP Gateway
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, HttpUrl, validator, field_validator


# ============================================================================
# MODELOS DE AUTENTICACIÓN
# ============================================================================

class LoginRequest(BaseModel):
    """Request de login"""
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)


class LoginResponse(BaseModel):
    """Response de login exitoso"""
    success: bool
    message: str
    user: Optional[Dict[str, Any]] = None


# ============================================================================
# MODELOS DE CONFIGURACIÓN DE APIs
# ============================================================================

class APIConfigWeb(BaseModel):
    """Configuración de API para formulario web"""
    name: str = Field(..., description="ID único de la API", min_length=1, max_length=50)
    display_name: str = Field(..., description="Nombre para mostrar", min_length=1)
    description: Optional[str] = Field(default="", description="Descripción de la API")
    enabled: bool = Field(default=True, description="API habilitada")

    # OpenAPI source
    openapi_source: str = Field(..., description="'file' o 'url'")
    openapi_path: Optional[str] = Field(default=None, description="Ruta al archivo OpenAPI")
    openapi_url: Optional[str] = Field(default=None, description="URL de la especificación OpenAPI")

    # Backend config
    backend_url: str = Field(..., description="URL base del backend")
    backend_timeout: int = Field(default=30, ge=1, le=300, description="Timeout en segundos")

    # Auth
    auth_type: str = Field(
        default="none",
        description="Tipo de autenticación: bearer, api_key, basic, oauth2, none"
    )
    auth_token_env: Optional[str] = Field(
        default=None,
        description="Variable de entorno para el token"
    )
    auth_api_key_env: Optional[str] = Field(
        default=None,
        description="Variable de entorno para API key"
    )
    auth_header_name: Optional[str] = Field(
        default="X-API-Key",
        description="Nombre del header para API key"
    )
    auth_username_env: Optional[str] = Field(
        default=None,
        description="Variable de entorno para username (basic auth)"
    )
    auth_password_env: Optional[str] = Field(
        default=None,
        description="Variable de entorno para password (basic auth)"
    )

    # Access control
    allowed_teams: List[str] = Field(
        default_factory=list,
        description="Nombres de equipos permitidos"
    )
    rate_limit_per_minute: int = Field(default=100, ge=1, description="Rate limit por minuto")

    # Conversion settings
    exclude_paths: List[str] = Field(
        default_factory=list,
        description="Paths a excluir (soporta wildcards)"
    )
    include_methods: List[str] = Field(
        default_factory=lambda: ["GET", "POST", "PUT", "DELETE", "PATCH"],
        description="Métodos HTTP a incluir"
    )

    @field_validator('openapi_source')
    def validate_openapi_source(cls, v):
        """Validar que el source sea válido"""
        if v not in ['file', 'url']:
            raise ValueError("openapi_source debe ser 'file' o 'url'")
        return v

    @field_validator('openapi_path')
    def validate_openapi_path(cls, v, values):
        """Validar que si source es file, se proporcione path"""
        if values.get('openapi_source') == 'file' and not v:
            raise ValueError("openapi_path es requerido cuando openapi_source es 'file'")
        return v

    @field_validator('openapi_url')
    def validate_openapi_url(cls, v, values):
        """Validar que si source es url, se proporcione url"""
        if values.get('openapi_source') == 'url' and not v:
            raise ValueError("openapi_url es requerido cuando openapi_source es 'url'")
        return v

    @field_validator('auth_type')
    def validate_auth_type(cls, v):
        """Validar tipo de autenticación"""
        valid_types = ['none', 'bearer', 'api_key', 'basic', 'oauth2']
        if v not in valid_types:
            raise ValueError(f"auth_type debe ser uno de: {', '.join(valid_types)}")
        return v


class APIResponse(BaseModel):
    """Response para operaciones con APIs"""
    success: bool
    message: str
    api_name: Optional[str] = None
    data: Optional[Dict[str, Any]] = None


# ============================================================================
# MODELOS DE GESTIÓN DE EQUIPOS
# ============================================================================

class TeamConfigWeb(BaseModel):
    """Configuración de equipo para formulario web"""
    name: str = Field(..., description="Nombre del equipo", min_length=1, max_length=50)
    api_key: Optional[str] = Field(
        default=None,
        description="API key del equipo (se genera automáticamente si no se proporciona)"
    )
    allowed_apis: List[str] = Field(
        default_factory=list,
        description="APIs permitidas (usar ['*'] para todas)"
    )
    description: str = Field(default="", description="Descripción del equipo")

    # Metadata
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @field_validator('allowed_apis')
    def validate_allowed_apis(cls, v):
        """Validar que se especifique al menos una API"""
        if not v or len(v) == 0:
            raise ValueError("Debe especificar al menos una API permitida")
        return v


class TeamResponse(BaseModel):
    """Response para operaciones con equipos"""
    success: bool
    message: str
    team_name: Optional[str] = None
    api_key: Optional[str] = None
    data: Optional[Dict[str, Any]] = None


# ============================================================================
# MODELOS DE MÉTRICAS
# ============================================================================

class APIMetrics(BaseModel):
    """Métricas de una API específica"""
    api_name: str
    display_name: str
    enabled: bool
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    avg_response_time_ms: float = 0.0
    last_request_at: Optional[datetime] = None
    success_rate: float = 0.0


class SystemMetrics(BaseModel):
    """Métricas generales del sistema"""
    uptime_seconds: int
    uptime_formatted: str
    total_apis: int
    active_apis: int
    inactive_apis: int
    total_teams: int
    total_requests: int
    successful_requests: int
    failed_requests: int
    requests_per_minute: float
    memory_usage_mb: float
    memory_percent: float
    cpu_percent: float
    timestamp: datetime


class MetricsResponse(BaseModel):
    """Response con métricas del sistema"""
    system: SystemMetrics
    apis: List[APIMetrics]


# ============================================================================
# MODELOS DE LOGS
# ============================================================================

class LogEntry(BaseModel):
    """Entrada de log"""
    timestamp: str
    level: str
    message: str
    module: Optional[str] = None


class LogsResponse(BaseModel):
    """Response con logs"""
    logs: List[LogEntry]
    total: int
    filtered: int


# ============================================================================
# MODELOS GENÉRICOS
# ============================================================================

class SuccessResponse(BaseModel):
    """Response genérica de éxito"""
    success: bool = True
    message: str


class ErrorResponse(BaseModel):
    """Response genérica de error"""
    success: bool = False
    error: str
    detail: Optional[str] = None


class PaginationParams(BaseModel):
    """Parámetros de paginación"""
    page: int = Field(default=1, ge=1)
    per_page: int = Field(default=20, ge=1, le=100)
    sort_by: Optional[str] = None
    sort_order: str = Field(default="asc", pattern="^(asc|desc)$")


class ValidationRequest(BaseModel):
    """Request para validar especificación OpenAPI"""
    content: str = Field(..., description="Contenido de la especificación OpenAPI")
    format: str = Field(default="yaml", description="Formato: yaml o json")


class ValidationResponse(BaseModel):
    """Response de validación"""
    valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    info: Optional[Dict[str, Any]] = None
