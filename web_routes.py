"""
Rutas web para el panel de administración del FastMCP Gateway
Este módulo contiene todas las rutas HTTP para la interfaz web
"""

import json
import logging
import os
import secrets
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import psutil
import yaml
from fastapi import Form, HTTPException, Request, Response, Depends
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from auth import WebAuthManager
from models import (
    APIConfigWeb,
    APIMetrics,
    APIResponse,
    LoginRequest,
    LoginResponse,
    SystemMetrics,
    TeamConfigWeb,
    TeamResponse,
    SuccessResponse,
    ErrorResponse,
    LogsResponse,
    LogEntry
)

logger = logging.getLogger("fastmcp_gateway.web_routes")


class WebAdminRoutes:
    """Clase que maneja todas las rutas del panel web"""

    def __init__(self, gateway_instance):
        """
        Inicializar rutas web

        Args:
            gateway_instance: Instancia de FastMCPGateway
        """
        self.gateway = gateway_instance
        self.web_auth: Optional[WebAuthManager] = None
        self.templates: Optional[Jinja2Templates] = None
        self.start_time = datetime.utcnow()

        logger.info("[WebAdminRoutes:__init__] - Web admin routes initialized")

    def setup(self, web_auth: WebAuthManager, templates: Jinja2Templates):
        """
        Configurar autenticación y templates

        Args:
            web_auth: Gestor de autenticación
            templates: Motor de templates Jinja2
        """
        self.web_auth = web_auth
        self.templates = templates

        # Registrar todas las rutas
        self._register_auth_routes()
        self._register_dashboard_routes()
        self._register_api_routes()
        self._register_team_routes()
        self._register_metrics_routes()
        self._register_log_routes()

        logger.info("[WebAdminRoutes:setup] - All web routes registered")

    def _register_auth_routes(self):
        """Registrar rutas de autenticación"""

        @self.gateway.app.get("/admin", response_class=HTMLResponse, tags=["Web Admin"])
        async def admin_login_page(request: Request):
            """Página de login"""
            return self.templates.TemplateResponse(
                "login.html",
                {
                    "request": request,
                    "company_name": self.gateway.config.get('web_admin', {}).get('ui', {}).get('company_name', 'FastMCP Gateway')
                }
            )

        @self.gateway.app.post("/admin/login", tags=["Web Admin"])
        async def admin_login(
            response: Response,
            username: str = Form(...),
            password: str = Form(...)
        ):
            """Procesar login"""
            logger.info(f"[WebAdminRoutes:admin_login] - Login attempt [username={username}]")

            # Verificar credenciales
            if not self.web_auth.verify_password(username, password):
                logger.warning(f"[WebAdminRoutes:admin_login] - Invalid credentials [username={username}]")
                raise HTTPException(status_code=401, detail="Invalid credentials")

            # Crear token de sesión
            token = self.web_auth.create_session_token(username)

            # Setear cookie
            response.set_cookie(
                key="session_token",
                value=token,
                httponly=True,
                secure=False,  # Cambiar a True en producción con HTTPS
                samesite="lax",
                max_age=self.web_auth.token_expiry_hours * 3600
            )

            logger.info(f"[WebAdminRoutes:admin_login] - Login successful [username={username}]")

            return {"success": True, "message": "Login successful", "redirect": "/admin/dashboard"}

        @self.gateway.app.post("/admin/logout", tags=["Web Admin"])
        async def admin_logout(response: Response):
            """Cerrar sesión"""
            response.delete_cookie(key="session_token")
            logger.info("[WebAdminRoutes:admin_logout] - User logged out")
            return {"success": True, "message": "Logged out", "redirect": "/admin"}

    def _register_dashboard_routes(self):
        """Registrar rutas del dashboard"""

        @self.gateway.app.get("/admin/dashboard", response_class=HTMLResponse, tags=["Web Admin"])
        async def admin_dashboard(
            request: Request,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Dashboard principal"""
            metrics = self._get_system_metrics()

            return self.templates.TemplateResponse(
                "dashboard.html",
                {
                    "request": request,
                    "user": user,
                    "metrics": metrics.dict(),
                    "apis": [api.dict() for api in self.gateway.config.apis],
                    "teams": [team.dict() for team in self.gateway.config.teams],
                    "ui_config": self.gateway.config.get('web_admin', {}).get('ui', {})
                }
            )

    def _register_api_routes(self):
        """Registrar rutas de gestión de APIs"""

        @self.gateway.app.get("/admin/apis", response_class=HTMLResponse, tags=["Web Admin - APIs"])
        async def list_apis_web(
            request: Request,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Lista de APIs configuradas"""
            apis_data = []
            for api in self.gateway.config.apis:
                api_dict = api.dict()
                api_dict['is_loaded'] = api.name in self.gateway.mcp_servers
                apis_data.append(api_dict)

            return self.templates.TemplateResponse(
                "apis.html",
                {
                    "request": request,
                    "user": user,
                    "apis": apis_data,
                    "ui_config": self.gateway.config.get('web_admin', {}).get('ui', {})
                }
            )

        @self.gateway.app.get("/admin/api/apis-json", tags=["Web Admin - APIs"])
        async def get_apis_json(user = Depends(self.web_auth.get_current_user)):
            """Obtener lista de APIs en JSON"""
            apis_data = []
            for api in self.gateway.config.apis:
                api_dict = api.dict()
                api_dict['is_loaded'] = api.name in self.gateway.mcp_servers
                apis_data.append(api_dict)

            return {"apis": apis_data, "total": len(apis_data)}

        @self.gateway.app.post("/admin/api/apis", tags=["Web Admin - APIs"])
        async def create_api_web(
            api_config: APIConfigWeb,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Crear nueva API"""
            # Verificar permisos de admin
            self.web_auth.require_admin(user)

            # Verificar que no existe
            if any(api.name == api_config.name for api in self.gateway.config.apis):
                raise HTTPException(status_code=400, detail=f"API '{api_config.name}' already exists")

            logger.info(f"[WebAdminRoutes:create_api_web] - Creating new API [name={api_config.name}, user={user['username']}]")

            try:
                # Convertir a formato config.yaml
                new_api_config = self._web_api_to_config(api_config)

                # Agregar a config
                self.gateway.config.apis.append(new_api_config)

                # Guardar config.yaml
                self._save_config()

                # Cargar la nueva API
                await self.gateway.load_apis()

                logger.info(f"[WebAdminRoutes:create_api_web] - API created successfully [name={api_config.name}]")

                return APIResponse(
                    success=True,
                    message=f"API '{api_config.name}' created successfully",
                    api_name=api_config.name
                )

            except Exception as e:
                logger.error(f"[WebAdminRoutes:create_api_web] - Error creating API [name={api_config.name}, error={str(e)}]")
                raise HTTPException(status_code=500, detail=str(e))

        @self.gateway.app.put("/admin/api/apis/{api_name}", tags=["Web Admin - APIs"])
        async def update_api_web(
            api_name: str,
            api_config: APIConfigWeb,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Actualizar API existente"""
            self.web_auth.require_admin(user)

            logger.info(f"[WebAdminRoutes:update_api_web] - Updating API [name={api_name}, user={user['username']}]")

            try:
                # Buscar API
                api_index = None
                for i, api in enumerate(self.gateway.config.apis):
                    if api.name == api_name:
                        api_index = i
                        break

                if api_index is None:
                    raise HTTPException(status_code=404, detail=f"API '{api_name}' not found")

                # Actualizar config
                updated_config = self._web_api_to_config(api_config)
                self.gateway.config.apis[api_index] = updated_config

                # Guardar
                self._save_config()

                # Recargar APIs
                await self.gateway.load_apis()

                logger.info(f"[WebAdminRoutes:update_api_web] - API updated successfully [name={api_name}]")

                return APIResponse(
                    success=True,
                    message=f"API '{api_name}' updated successfully",
                    api_name=api_name
                )

            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"[WebAdminRoutes:update_api_web] - Error updating API [name={api_name}, error={str(e)}]")
                raise HTTPException(status_code=500, detail=str(e))

        @self.gateway.app.delete("/admin/api/apis/{api_name}", tags=["Web Admin - APIs"])
        async def delete_api_web(
            api_name: str,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Eliminar API"""
            self.web_auth.require_admin(user)

            logger.info(f"[WebAdminRoutes:delete_api_web] - Deleting API [name={api_name}, user={user['username']}]")

            try:
                # Buscar y remover
                original_count = len(self.gateway.config.apis)
                self.gateway.config.apis = [api for api in self.gateway.config.apis if api.name != api_name]

                if len(self.gateway.config.apis) == original_count:
                    raise HTTPException(status_code=404, detail=f"API '{api_name}' not found")

                # Remover servidor MCP
                if api_name in self.gateway.mcp_servers:
                    del self.gateway.mcp_servers[api_name]

                # Cerrar cliente HTTP
                if api_name in self.gateway.http_clients:
                    await self.gateway.http_clients[api_name].aclose()
                    del self.gateway.http_clients[api_name]

                # Guardar
                self._save_config()

                logger.info(f"[WebAdminRoutes:delete_api_web] - API deleted successfully [name={api_name}]")

                return APIResponse(
                    success=True,
                    message=f"API '{api_name}' deleted successfully",
                    api_name=api_name
                )

            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"[WebAdminRoutes:delete_api_web] - Error deleting API [name={api_name}, error={str(e)}]")
                raise HTTPException(status_code=500, detail=str(e))

        @self.gateway.app.post("/admin/api/apis/{api_name}/toggle", tags=["Web Admin - APIs"])
        async def toggle_api_web(
            api_name: str,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Activar/Desactivar API"""
            self.web_auth.require_admin(user)

            logger.info(f"[WebAdminRoutes:toggle_api_web] - Toggling API [name={api_name}, user={user['username']}]")

            try:
                # Buscar API
                api_config = None
                for api in self.gateway.config.apis:
                    if api.name == api_name:
                        api_config = api
                        break

                if not api_config:
                    raise HTTPException(status_code=404, detail=f"API '{api_name}' not found")

                # Toggle enabled
                api_config.enabled = not api_config.enabled

                # Guardar
                self._save_config()

                # Recargar APIs
                await self.gateway.load_apis()

                status = "enabled" if api_config.enabled else "disabled"
                logger.info(f"[WebAdminRoutes:toggle_api_web] - API toggled [name={api_name}, status={status}]")

                return APIResponse(
                    success=True,
                    message=f"API '{api_name}' {status}",
                    api_name=api_name,
                    data={"enabled": api_config.enabled}
                )

            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"[WebAdminRoutes:toggle_api_web] - Error toggling API [name={api_name}, error={str(e)}]")
                raise HTTPException(status_code=500, detail=str(e))

    def _register_team_routes(self):
        """Registrar rutas de gestión de equipos"""

        @self.gateway.app.get("/admin/teams", response_class=HTMLResponse, tags=["Web Admin - Teams"])
        async def list_teams_web(
            request: Request,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Lista de equipos"""
            teams_data = [team.dict() for team in self.gateway.config.teams]

            return self.templates.TemplateResponse(
                "teams.html",
                {
                    "request": request,
                    "user": user,
                    "teams": teams_data,
                    "ui_config": self.gateway.config.get('web_admin', {}).get('ui', {})
                }
            )

        @self.gateway.app.get("/admin/api/teams-json", tags=["Web Admin - Teams"])
        async def get_teams_json(user = Depends(self.web_auth.get_current_user)):
            """Obtener lista de equipos en JSON"""
            teams_data = [team.dict() for team in self.gateway.config.teams]
            return {"teams": teams_data, "total": len(teams_data)}

        @self.gateway.app.post("/admin/api/teams", tags=["Web Admin - Teams"])
        async def create_team_web(
            team_config: TeamConfigWeb,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Crear nuevo equipo"""
            self.web_auth.require_admin(user)

            # Verificar que no existe
            if any(team.name == team_config.name for team in self.gateway.config.teams):
                raise HTTPException(status_code=400, detail=f"Team '{team_config.name}' already exists")

            logger.info(f"[WebAdminRoutes:create_team_web] - Creating new team [name={team_config.name}, user={user['username']}]")

            try:
                # Generar API key si no se proporciona
                if not team_config.api_key:
                    team_config.api_key = f"sk-team-{team_config.name}-{secrets.token_urlsafe(16)}"

                # Convertir a formato config
                from gateway import TeamConfig
                new_team = TeamConfig(
                    name=team_config.name,
                    api_key=team_config.api_key,
                    allowed_apis=team_config.allowed_apis,
                    description=team_config.description
                )

                # Agregar a config
                self.gateway.config.teams.append(new_team)

                # Actualizar teams_by_key
                self.gateway.teams_by_key[new_team.api_key] = new_team

                # Guardar
                self._save_config()

                logger.info(f"[WebAdminRoutes:create_team_web] - Team created successfully [name={team_config.name}]")

                return TeamResponse(
                    success=True,
                    message=f"Team '{team_config.name}' created successfully",
                    team_name=team_config.name,
                    api_key=team_config.api_key
                )

            except Exception as e:
                logger.error(f"[WebAdminRoutes:create_team_web] - Error creating team [name={team_config.name}, error={str(e)}]")
                raise HTTPException(status_code=500, detail=str(e))

        @self.gateway.app.delete("/admin/api/teams/{team_name}", tags=["Web Admin - Teams"])
        async def delete_team_web(
            team_name: str,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Eliminar equipo"""
            self.web_auth.require_admin(user)

            logger.info(f"[WebAdminRoutes:delete_team_web] - Deleting team [name={team_name}, user={user['username']}]")

            try:
                # Buscar equipo
                team_to_remove = None
                for team in self.gateway.config.teams:
                    if team.name == team_name:
                        team_to_remove = team
                        break

                if not team_to_remove:
                    raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")

                # Remover de config
                self.gateway.config.teams = [t for t in self.gateway.config.teams if t.name != team_name]

                # Remover de teams_by_key
                if team_to_remove.api_key in self.gateway.teams_by_key:
                    del self.gateway.teams_by_key[team_to_remove.api_key]

                # Guardar
                self._save_config()

                logger.info(f"[WebAdminRoutes:delete_team_web] - Team deleted successfully [name={team_name}]")

                return TeamResponse(
                    success=True,
                    message=f"Team '{team_name}' deleted successfully",
                    team_name=team_name
                )

            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"[WebAdminRoutes:delete_team_web] - Error deleting team [name={team_name}, error={str(e)}]")
                raise HTTPException(status_code=500, detail=str(e))

        @self.gateway.app.post("/admin/api/teams/{team_name}/regenerate-key", tags=["Web Admin - Teams"])
        async def regenerate_team_key(
            team_name: str,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Regenerar API key de equipo"""
            self.web_auth.require_admin(user)

            logger.info(f"[WebAdminRoutes:regenerate_team_key] - Regenerating key [team={team_name}, user={user['username']}]")

            try:
                # Buscar equipo
                team_config = None
                for team in self.gateway.config.teams:
                    if team.name == team_name:
                        team_config = team
                        break

                if not team_config:
                    raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")

                # Remover key antigua de teams_by_key
                if team_config.api_key in self.gateway.teams_by_key:
                    del self.gateway.teams_by_key[team_config.api_key]

                # Generar nueva key
                new_key = f"sk-team-{team_name}-{secrets.token_urlsafe(16)}"
                team_config.api_key = new_key

                # Actualizar teams_by_key
                self.gateway.teams_by_key[new_key] = team_config

                # Guardar
                self._save_config()

                logger.info(f"[WebAdminRoutes:regenerate_team_key] - Key regenerated successfully [team={team_name}]")

                return TeamResponse(
                    success=True,
                    message=f"API key regenerated for team '{team_name}'",
                    team_name=team_name,
                    api_key=new_key
                )

            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"[WebAdminRoutes:regenerate_team_key] - Error regenerating key [team={team_name}, error={str(e)}]")
                raise HTTPException(status_code=500, detail=str(e))

    def _register_metrics_routes(self):
        """Registrar rutas de métricas"""

        @self.gateway.app.get("/admin/metrics", response_class=HTMLResponse, tags=["Web Admin - Metrics"])
        async def metrics_dashboard(
            request: Request,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Dashboard de métricas"""
            return self.templates.TemplateResponse(
                "metrics.html",
                {
                    "request": request,
                    "user": user,
                    "ui_config": self.gateway.config.get('web_admin', {}).get('ui', {})
                }
            )

        @self.gateway.app.get("/admin/api/metrics", tags=["Web Admin - Metrics"])
        async def get_metrics_json(user = Depends(self.web_auth.get_current_user)):
            """Obtener métricas en JSON"""
            system_metrics = self._get_system_metrics()

            # Métricas por API
            api_metrics = []
            for api in self.gateway.config.apis:
                metrics = self._get_api_metrics(api.name)
                api_metrics.append(metrics)

            return {
                "system": system_metrics.dict(),
                "apis": [m.dict() for m in api_metrics]
            }

    def _register_log_routes(self):
        """Registrar rutas de logs"""

        @self.gateway.app.get("/admin/logs", response_class=HTMLResponse, tags=["Web Admin - Logs"])
        async def view_logs(
            request: Request,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Visualizar logs"""
            return self.templates.TemplateResponse(
                "logs.html",
                {
                    "request": request,
                    "user": user,
                    "ui_config": self.gateway.config.get('web_admin', {}).get('ui', {})
                }
            )

        @self.gateway.app.get("/admin/api/logs", tags=["Web Admin - Logs"])
        async def get_logs_json(
            lines: int = 100,
            level: Optional[str] = None,
            user = Depends(self.web_auth.get_current_user)
        ):
            """Obtener últimas líneas de log en JSON"""
            try:
                log_file = Path("logs/gateway.log")

                if not log_file.exists():
                    return LogsResponse(logs=[], total=0, filtered=0)

                # Leer últimas líneas
                with open(log_file, 'r') as f:
                    all_lines = f.readlines()

                recent_lines = all_lines[-lines:] if len(all_lines) > lines else all_lines

                # Parsear logs
                logs = []
                for line in recent_lines:
                    try:
                        # Intentar parsear como JSON
                        log_data = json.loads(line)
                        entry = LogEntry(
                            timestamp=log_data.get('timestamp', ''),
                            level=log_data.get('level', 'INFO'),
                            message=log_data.get('message', line),
                            module=log_data.get('module')
                        )

                        # Filtrar por nivel si se especifica
                        if level and entry.level != level.upper():
                            continue

                        logs.append(entry)
                    except json.JSONDecodeError:
                        # Si no es JSON, agregar como texto plano
                        logs.append(LogEntry(
                            timestamp=datetime.utcnow().isoformat(),
                            level="INFO",
                            message=line.strip()
                        ))

                return LogsResponse(
                    logs=logs,
                    total=len(all_lines),
                    filtered=len(logs)
                )

            except Exception as e:
                logger.error(f"[WebAdminRoutes:get_logs_json] - Error reading logs [error={str(e)}]")
                return LogsResponse(logs=[], total=0, filtered=0)

    # ========== MÉTODOS AUXILIARES ==========

    def _get_system_metrics(self) -> SystemMetrics:
        """Obtener métricas del sistema"""
        uptime = (datetime.utcnow() - self.start_time).total_seconds()
        uptime_formatted = self._format_uptime(uptime)

        # Contar APIs
        total_apis = len(self.gateway.config.apis)
        active_apis = len([api for api in self.gateway.config.apis if api.enabled])

        # Obtener uso de CPU y memoria
        process = psutil.Process()
        memory_info = process.memory_info()
        memory_mb = memory_info.rss / 1024 / 1024
        memory_percent = process.memory_percent()
        cpu_percent = process.cpu_percent(interval=0.1)

        return SystemMetrics(
            uptime_seconds=int(uptime),
            uptime_formatted=uptime_formatted,
            total_apis=total_apis,
            active_apis=active_apis,
            inactive_apis=total_apis - active_apis,
            total_teams=len(self.gateway.config.teams),
            total_requests=0,  # TODO: Implementar contador real
            successful_requests=0,
            failed_requests=0,
            requests_per_minute=0.0,
            memory_usage_mb=memory_mb,
            memory_percent=memory_percent,
            cpu_percent=cpu_percent,
            timestamp=datetime.utcnow()
        )

    def _get_api_metrics(self, api_name: str) -> APIMetrics:
        """Obtener métricas de una API específica"""
        api_config = next((api for api in self.gateway.config.apis if api.name == api_name), None)

        if not api_config:
            return APIMetrics(
                api_name=api_name,
                display_name=api_name,
                enabled=False
            )

        # TODO: Implementar métricas reales desde Prometheus
        return APIMetrics(
            api_name=api_name,
            display_name=api_config.display_name,
            enabled=api_config.enabled,
            total_requests=0,
            successful_requests=0,
            failed_requests=0,
            avg_response_time_ms=0.0,
            success_rate=0.0
        )

    def _format_uptime(self, seconds: float) -> str:
        """Formatear uptime en formato legible"""
        days = int(seconds // 86400)
        hours = int((seconds % 86400) // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)

        parts = []
        if days > 0:
            parts.append(f"{days}d")
        if hours > 0:
            parts.append(f"{hours}h")
        if minutes > 0:
            parts.append(f"{minutes}m")
        if secs > 0 or not parts:
            parts.append(f"{secs}s")

        return " ".join(parts)

    def _web_api_to_config(self, web_api: APIConfigWeb):
        """Convertir APIConfigWeb a formato config.yaml"""
        from gateway import APIConfig, OpenAPIConfig, BackendConfig, AuthConfig, AccessConfig, ConversionConfig, RateLimitConfig

        # OpenAPI config
        openapi_config = OpenAPIConfig(
            path=web_api.openapi_path if web_api.openapi_source == 'file' else None,
            url=web_api.openapi_url if web_api.openapi_source == 'url' else None
        )

        # Auth config
        auth_config = None
        if web_api.auth_type != 'none':
            auth_config = AuthConfig(
                type=web_api.auth_type,
                token=f"${{{web_api.auth_token_env}}}" if web_api.auth_token_env else None,
                api_key=f"${{{web_api.auth_api_key_env}}}" if web_api.auth_api_key_env else None,
                header_name=web_api.auth_header_name,
                username=f"${{{web_api.auth_username_env}}}" if web_api.auth_username_env else None,
                password=f"${{{web_api.auth_password_env}}}" if web_api.auth_password_env else None
            )

        # Backend config
        backend_config = BackendConfig(
            base_url=web_api.backend_url,
            timeout=web_api.backend_timeout,
            auth=auth_config
        )

        # Access config
        access_config = AccessConfig(
            teams=web_api.allowed_teams,
            rate_limit=RateLimitConfig(requests_per_minute=web_api.rate_limit_per_minute)
        )

        # Conversion config
        conversion_config = ConversionConfig(
            exclude_paths=web_api.exclude_paths,
            include_methods=web_api.include_methods
        )

        # API config completa
        return APIConfig(
            name=web_api.name,
            display_name=web_api.display_name,
            description=web_api.description,
            enabled=web_api.enabled,
            openapi=openapi_config,
            backend=backend_config,
            access=access_config,
            conversion=conversion_config
        )

    def _save_config(self):
        """Guardar configuración actual a config.yaml"""
        try:
            # Convertir config a dict
            config_dict = {
                'gateway': self.gateway.config.gateway.dict(),
                'web_admin': self.gateway.config.dict().get('web_admin', {}),
                'apis': [api.dict() for api in self.gateway.config.apis],
                'teams': [team.dict() for team in self.gateway.config.teams],
                'observability': self.gateway.config.observability.dict()
            }

            # Escribir a archivo
            with open(self.gateway.config_path, 'w') as f:
                yaml.dump(config_dict, f, default_flow_style=False, allow_unicode=True)

            logger.info(f"[WebAdminRoutes:_save_config] - Configuration saved to {self.gateway.config_path}")

        except Exception as e:
            logger.error(f"[WebAdminRoutes:_save_config] - Error saving configuration [error={str(e)}]")
            raise
