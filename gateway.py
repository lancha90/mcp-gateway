#!/usr/bin/env python3
"""
FastMCP Gateway - Enterprise API to MCP Server Gateway
Convierte especificaciones OpenAPI en servidores MCP usando FastMCP
"""

import asyncio
import json
import logging
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
import yaml
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Header, Request, Depends
from fastapi.responses import JSONResponse, PlainTextResponse
from fastmcp import FastMCP
from prometheus_client import Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field, validator


# ============================================================================
# CONFIGURACIÓN DE LOGGING
# ============================================================================

def setup_logging(level: str = "INFO", format_type: str = "json") -> logging.Logger:
    """Configura el sistema de logging"""
    logger = logging.getLogger("fastmcp_gateway")
    logger.setLevel(getattr(logging, level.upper()))

    handler = logging.StreamHandler()

    if format_type == "json":
        formatter = logging.Formatter(
            '{"timestamp": "%(asctime)s", "level": "%(levelname)s", "message": "%(message)s", "module": "%(name)s"}'
        )
    else:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )

    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger


logger = setup_logging()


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

    @validator('path', 'url')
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


class Config(BaseModel):
    """Configuración completa del sistema"""
    gateway: GatewayConfig
    apis: List[APIConfig]
    teams: List[TeamConfig] = Field(default_factory=list)
    observability: ObservabilityConfig = Field(default_factory=ObservabilityConfig)


# ============================================================================
# MÉTRICAS PROMETHEUS
# ============================================================================

class Metrics:
    """Métricas del gateway"""

    def __init__(self):
        self.requests_total = Counter(
            'gateway_requests_total',
            'Total de requests al gateway',
            ['endpoint', 'method', 'status']
        )

        self.apis_loaded = Gauge(
            'gateway_apis_loaded',
            'Número de APIs cargadas'
        )

        self.teams_configured = Gauge(
            'gateway_teams_configured',
            'Número de equipos configurados'
        )

        self.request_duration = Histogram(
            'gateway_request_duration_seconds',
            'Duración de requests',
            ['endpoint']
        )

        self.api_calls = Counter(
            'gateway_api_calls_total',
            'Total de llamadas a APIs backend',
            ['api_name', 'status']
        )


metrics = Metrics()


# ============================================================================
# UTILIDADES
# ============================================================================

def replace_env_variables(config_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    Reemplaza variables de entorno en formato ${VAR_NAME} recursivamente

    Args:
        config_dict: Diccionario de configuración

    Returns:
        Diccionario con variables reemplazadas
    """
    def replace_value(value: Any) -> Any:
        if isinstance(value, str):
            # Buscar patrón ${VAR_NAME}
            pattern = r'\$\{([^}]+)\}'
            matches = re.findall(pattern, value)
            for match in matches:
                env_value = os.getenv(match, '')
                if not env_value:
                    logger.warning(f"[gateway:replace_env_variables] - Environment variable not found [var={match}]")
                value = value.replace(f'${{{match}}}', env_value)
            return value
        elif isinstance(value, dict):
            return {k: replace_value(v) for k, v in value.items()}
        elif isinstance(value, list):
            return [replace_value(item) for item in value]
        return value

    return replace_value(config_dict)


async def load_openapi_spec(openapi_config: OpenAPIConfig) -> Dict[str, Any]:
    """
    Carga una especificación OpenAPI desde archivo o URL

    Args:
        openapi_config: Configuración de OpenAPI

    Returns:
        Diccionario con la especificación OpenAPI
    """
    try:
        # Cargar desde archivo
        if openapi_config.path:
            path = Path(openapi_config.path)
            if not path.exists():
                raise FileNotFoundError(f"OpenAPI spec file not found [path={openapi_config.path}]")

            logger.info(f"[gateway:load_openapi_spec] - Loading OpenAPI spec from file [path={openapi_config.path}]")

            with open(path, 'r') as f:
                if path.suffix in ['.yaml', '.yml']:
                    return yaml.safe_load(f)
                else:
                    return json.load(f)

        # Cargar desde URL
        elif openapi_config.url:
            logger.info(f"[gateway:load_openapi_spec] - Loading OpenAPI spec from URL [url={openapi_config.url}]")

            async with httpx.AsyncClient() as client:
                response = await client.get(openapi_config.url)
                response.raise_for_status()

                # Detectar formato por URL o content-type
                if 'yaml' in openapi_config.url.lower() or 'yml' in openapi_config.url.lower():
                    return yaml.safe_load(response.text)
                else:
                    return response.json()

        else:
            raise ValueError("No se proporcionó path ni url para la especificación OpenAPI")

    except Exception as e:
        logger.error(f"[gateway:load_openapi_spec] - Error loading OpenAPI spec [error={str(e)}]")
        raise


def create_http_client(backend_config: BackendConfig) -> httpx.AsyncClient:
    """
    Crea un cliente HTTP configurado con autenticación

    Args:
        backend_config: Configuración del backend

    Returns:
        Cliente HTTP configurado
    """
    headers = {}
    auth = None

    if backend_config.auth:
        auth_config = backend_config.auth

        if auth_config.type == "bearer":
            if auth_config.token:
                headers["Authorization"] = f"Bearer {auth_config.token}"

        elif auth_config.type == "api_key":
            if auth_config.api_key and auth_config.header_name:
                headers[auth_config.header_name] = auth_config.api_key

        elif auth_config.type == "basic":
            if auth_config.username and auth_config.password:
                auth = httpx.BasicAuth(auth_config.username, auth_config.password)

        elif auth_config.type == "oauth2":
            logger.warning(f"[gateway:create_http_client] - OAuth2 authentication not yet implemented, using bearer token as fallback")
            if auth_config.token:
                headers["Authorization"] = f"Bearer {auth_config.token}"

    client = httpx.AsyncClient(
        base_url=backend_config.base_url,
        headers=headers,
        auth=auth,
        timeout=backend_config.timeout
    )

    logger.debug(f"[gateway:create_http_client] - HTTP client created [base_url={backend_config.base_url}, timeout={backend_config.timeout}]")

    return client


# ============================================================================
# CLASE PRINCIPAL: FastMCPGateway
# ============================================================================

class FastMCPGateway:
    """Gateway principal que gestiona múltiples servidores MCP"""

    def __init__(self, config_path: str = "config.yaml"):
        """
        Inicializa el gateway

        Args:
            config_path: Ruta al archivo de configuración
        """
        self.config_path = config_path
        self.config: Optional[Config] = None
        self.mcp_servers: Dict[str, FastMCP] = {}
        self.http_clients: Dict[str, httpx.AsyncClient] = {}
        self.teams_by_key: Dict[str, TeamConfig] = {}
        self.app = FastAPI(title="FastMCP Gateway")

        # Configurar rutas
        self._setup_routes()

    def _setup_routes(self):
        """Configura las rutas de la API"""

        @self.app.get("/health")
        async def health_check():
            """Health check endpoint"""
            return {
                "status": "healthy",
                "timestamp": datetime.utcnow().isoformat(),
                "apis_loaded": len(self.mcp_servers),
                "gateway": self.config.gateway.name if self.config else "not loaded"
            }

        @self.app.get("/v1/apis")
        async def list_apis(team: TeamConfig = Depends(self.verify_auth)):
            """Lista las APIs disponibles para el equipo autenticado"""
            available_apis = []

            for api_name, mcp_server in self.mcp_servers.items():
                # Verificar si el equipo tiene acceso
                if "*" in team.allowed_apis or api_name in team.allowed_apis:
                    api_config = next((api for api in self.config.apis if api.name == api_name), None)
                    if api_config:
                        available_apis.append({
                            "name": api_name,
                            "display_name": api_config.display_name,
                            "description": api_config.description,
                            "enabled": api_config.enabled,
                            "base_url": api_config.backend.base_url
                        })

            return {
                "team": team.name,
                "apis": available_apis,
                "total": len(available_apis)
            }

        @self.app.get("/v1/tools")
        async def list_tools(
            api: Optional[str] = None,
            team: TeamConfig = Depends(self.verify_auth)
        ):
            """Lista todas las herramientas MCP disponibles, opcionalmente filtradas por API"""
            tools = []

            for api_name, mcp_server in self.mcp_servers.items():
                # Verificar acceso del equipo
                if "*" not in team.allowed_apis and api_name not in team.allowed_apis:
                    continue

                # Filtrar por API si se especifica
                if api and api != api_name:
                    continue

                # Obtener herramientas del servidor MCP
                if hasattr(mcp_server, 'list_tools'):
                    try:
                        api_tools = await mcp_server.list_tools()
                        for tool in api_tools:
                            tools.append({
                                "api": api_name,
                                "tool": tool
                            })
                    except Exception as e:
                        logger.error(f"[gateway:list_tools] - Error listing tools from API [api={api_name}, error={str(e)}]")

            return {
                "team": team.name,
                "filter_api": api,
                "tools": tools,
                "total": len(tools)
            }

        @self.app.get("/v1/mcp/{api_name}")
        async def get_mcp_info(
            api_name: str,
            team: TeamConfig = Depends(self.verify_auth)
        ):
            """Obtiene información del servidor MCP de una API"""
            # Verificar que la API existe
            if api_name not in self.mcp_servers:
                raise HTTPException(status_code=404, detail=f"API not found [api={api_name}]")

            # Verificar acceso del equipo
            if "*" not in team.allowed_apis and api_name not in team.allowed_apis:
                raise HTTPException(status_code=403, detail=f"Access denied to API [api={api_name}]")

            api_config = next((api for api in self.config.apis if api.name == api_name), None)

            return {
                "api": api_name,
                "display_name": api_config.display_name if api_config else api_name,
                "description": api_config.description if api_config else None,
                "enabled": api_config.enabled if api_config else False,
                "backend_url": api_config.backend.base_url if api_config else None,
                "mcp_server_loaded": True
            }

        @self.app.post("/admin/reload")
        async def reload_config(authorization: str = Header(None)):
            """Recarga la configuración sin reiniciar el servidor"""
            # Verificar master key
            if not authorization:
                raise HTTPException(status_code=401, detail="Authorization header required")

            # Extraer el token del header
            token = authorization.replace("Bearer ", "")

            if token != self.config.gateway.master_key:
                raise HTTPException(status_code=403, detail="Invalid master key")

            logger.info("[gateway:reload_config] - Reloading configuration")

            try:
                # Cerrar clientes HTTP existentes
                for client in self.http_clients.values():
                    await client.aclose()

                # Recargar configuración
                await self.load_config()
                await self.load_apis()

                return {
                    "status": "reloaded",
                    "timestamp": datetime.utcnow().isoformat(),
                    "apis_loaded": len(self.mcp_servers),
                    "teams_configured": len(self.teams_by_key)
                }
            except Exception as e:
                logger.error(f"[gateway:reload_config] - Error reloading configuration [error={str(e)}]")
                raise HTTPException(status_code=500, detail=f"Reload failed: {str(e)}")

        @self.app.get("/metrics")
        async def get_metrics():
            """Endpoint de métricas Prometheus"""
            return PlainTextResponse(generate_latest())

        @self.app.middleware("http")
        async def metrics_middleware(request: Request, call_next):
            """Middleware para recolectar métricas"""
            start_time = datetime.utcnow()

            response = await call_next(request)

            # Registrar métricas
            duration = (datetime.utcnow() - start_time).total_seconds()
            metrics.requests_total.labels(
                endpoint=request.url.path,
                method=request.method,
                status=response.status_code
            ).inc()

            metrics.request_duration.labels(
                endpoint=request.url.path
            ).observe(duration)

            return response

    async def verify_auth(self, authorization: str = Header(None)) -> TeamConfig:
        """
        Verifica la autenticación mediante API key

        Args:
            authorization: Header de autorización

        Returns:
            Configuración del equipo autenticado
        """
        if not self.config.gateway.require_auth:
            # Si no se requiere autenticación, devolver un equipo por defecto
            return TeamConfig(
                name="default",
                api_key="",
                allowed_apis=["*"],
                description="Default team (auth disabled)"
            )

        if not authorization:
            raise HTTPException(status_code=401, detail="Authorization header required")

        # Extraer el token del header
        api_key = authorization.replace("Bearer ", "")

        # Buscar el equipo por API key
        team = self.teams_by_key.get(api_key)

        if not team:
            logger.warning(f"[gateway:verify_auth] - Invalid API key provided")
            raise HTTPException(status_code=403, detail="Invalid API key")

        logger.debug(f"[gateway:verify_auth] - Team authenticated [team={team.name}]")
        return team

    async def load_config(self):
        """Carga y valida la configuración desde el archivo YAML"""
        logger.info(f"[gateway:load_config] - Loading configuration [path={self.config_path}]")

        try:
            # Cargar variables de entorno
            load_dotenv()

            # Leer archivo de configuración
            with open(self.config_path, 'r') as f:
                config_dict = yaml.safe_load(f)

            # Reemplazar variables de entorno
            config_dict = replace_env_variables(config_dict)

            # Validar con Pydantic
            self.config = Config(**config_dict)

            # Actualizar nivel de logging
            setup_logging(
                level=self.config.observability.logging.get("level", "INFO"),
                format_type=self.config.observability.logging.get("format", "json")
            )

            # Indexar equipos por API key
            self.teams_by_key = {team.api_key: team for team in self.config.teams}

            # Actualizar métricas
            metrics.teams_configured.set(len(self.config.teams))

            logger.info(f"[gateway:load_config] - Configuration loaded successfully [apis={len(self.config.apis)}, teams={len(self.config.teams)}]")

        except FileNotFoundError:
            logger.error(f"[gateway:load_config] - Configuration file not found [path={self.config_path}]")
            raise
        except Exception as e:
            logger.error(f"[gateway:load_config] - Error loading configuration [error={str(e)}]")
            raise

    async def load_apis(self):
        """Carga todas las APIs configuradas y crea los servidores MCP"""
        logger.info("[gateway:load_apis] - Loading APIs")

        # Limpiar servidores existentes
        self.mcp_servers.clear()

        loaded_count = 0
        failed_count = 0

        for api_config in self.config.apis:
            if not api_config.enabled:
                logger.info(f"[gateway:load_apis] - API disabled, skipping [api={api_config.name}]")
                continue

            try:
                logger.info(f"[gateway:load_apis] - Loading API [api={api_config.name}, display_name={api_config.display_name}]")

                # Cargar especificación OpenAPI
                spec = await load_openapi_spec(api_config.openapi)

                # Crear cliente HTTP
                http_client = create_http_client(api_config.backend)
                self.http_clients[api_config.name] = http_client

                # Crear servidor MCP usando FastMCP.from_openapi()
                description = api_config.description or api_config.display_name

                mcp_server = FastMCP.from_openapi(
                    openapi_spec=spec,
                    client=http_client,
                    name=api_config.display_name,
                    description=description
                )

                # Almacenar servidor MCP
                self.mcp_servers[api_config.name] = mcp_server

                loaded_count += 1
                logger.info(f"[gateway:load_apis] - API loaded successfully [api={api_config.name}]")

            except Exception as e:
                failed_count += 1
                logger.error(f"[gateway:load_apis] - Failed to load API [api={api_config.name}, error={str(e)}]")
                # No fallar, continuar con las demás APIs
                continue

        # Actualizar métricas
        metrics.apis_loaded.set(loaded_count)

        logger.info(f"[gateway:load_apis] - API loading completed [loaded={loaded_count}, failed={failed_count}]")

        if loaded_count == 0:
            logger.warning("[gateway:load_apis] - No APIs loaded successfully!")

    def print_banner(self):
        """Imprime un banner informativo al inicio"""
        banner = f"""
╔══════════════════════════════════════════════════════════════╗
║            FastMCP Enterprise Gateway                        ║
╚══════════════════════════════════════════════════════════════╝

Gateway Name:    {self.config.gateway.name}
APIs Loaded:     {len(self.mcp_servers)}
Teams:           {len(self.config.teams)}
Auth Required:   {self.config.gateway.require_auth}

Server:          http://{self.config.gateway.host}:{self.config.gateway.port}
Metrics:         http://{self.config.gateway.host}:{self.config.observability.prometheus['port']}/metrics

APIs:
"""
        for api_name, mcp_server in self.mcp_servers.items():
            api_config = next((api for api in self.config.apis if api.name == api_name), None)
            if api_config:
                banner += f"  • {api_config.display_name} ({api_name})\n"
                banner += f"    Backend: {api_config.backend.base_url}\n"

        banner += "\n" + "═" * 64 + "\n"

        print(banner)
        logger.info("[gateway:print_banner] - Gateway started successfully")

    async def start(self):
        """Inicia el gateway"""
        try:
            # Cargar configuración
            await self.load_config()

            # Cargar APIs
            await self.load_apis()

            # Imprimir banner
            self.print_banner()

        except Exception as e:
            logger.error(f"[gateway:start] - Failed to start gateway [error={str(e)}]")
            sys.exit(1)

    async def shutdown(self):
        """Cierra el gateway correctamente"""
        logger.info("[gateway:shutdown] - Shutting down gateway")

        # Cerrar clientes HTTP
        for api_name, client in self.http_clients.items():
            try:
                await client.aclose()
                logger.debug(f"[gateway:shutdown] - HTTP client closed [api={api_name}]")
            except Exception as e:
                logger.error(f"[gateway:shutdown] - Error closing HTTP client [api={api_name}, error={str(e)}]")


# ============================================================================
# MAIN
# ============================================================================

async def main():
    """Función principal"""
    # Crear gateway
    gateway = FastMCPGateway(config_path="config.yaml")

    # Iniciar gateway
    await gateway.start()

    # Configurar servidor Uvicorn
    import uvicorn

    config = uvicorn.Config(
        gateway.app,
        host=gateway.config.gateway.host,
        port=gateway.config.gateway.port,
        log_level=gateway.config.gateway.log_level.lower()
    )

    server = uvicorn.Server(config)

    # Ejecutar servidor
    try:
        await server.serve()
    except KeyboardInterrupt:
        logger.info("[gateway:main] - Received shutdown signal")
    finally:
        await gateway.shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Gateway stopped by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"[gateway:main] - Fatal error [error={str(e)}]")
        sys.exit(1)
