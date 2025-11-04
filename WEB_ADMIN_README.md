# Panel de Administración Web - FastMCP Gateway

## 📦 Resumen de Archivos Creados

### ✅ Archivos Core
- `auth.py` - Sistema de autenticación con bcrypt y JWT
- `models.py` - Modelos Pydantic para la API web
- `web_routes.py` - Todas las rutas del panel web (autenticación, APIs, equipos, métricas, logs)
- `create_admin.py` - Script para generar hashes de contraseña

### ✅ Templates HTML
- `web/templates/base.html` - Template base con sidebar y navbar
- `web/templates/login.html` - Página de login
- `web/templates/dashboard.html` - Dashboard principal con métricas
- `web/templates/apis.html` - Gestión de APIs
- `web/templates/teams.html` - Gestión de equipos
- `web/templates/metrics.html` - Dashboard de métricas detalladas
- `web/templates/logs.html` - Visor de logs en tiempo real

### ✅ Archivos Estáticos
- `web/static/js/dashboard.js` - JavaScript con utilidades globales
- `web/static/css/dashboard.css` - CSS personalizado

### ✅ Configuración
- `config.yaml` - Actualizado con sección `web_admin`
- `.env.example` - Actualizado con variables del panel web
- `requirements.txt` - Actualizado con dependencias web

### ✅ Documentación
- `GATEWAY_WEB_INTEGRATION.md` - Guía completa de integración
- Este archivo (`WEB_ADMIN_README.md`)

## 🚀 Inicio Rápido (5 minutos)

### 1. Generar Contraseñas

```bash
# Modo interactivo (recomendado)
python create_admin.py --interactive

# O modo directo
python create_admin.py mi-contraseña-segura
```

Esto generará un hash bcrypt que debes copiar.

### 2. Configurar Variables de Entorno

Crea el archivo `.env` desde el template:

```bash
cp .env.example .env
```

Edita `.env` y actualiza:

```bash
# Web Admin
WEB_SESSION_SECRET=genera-una-clave-aleatoria-muy-larga-aqui
ADMIN_PASSWORD_HASH=$2b$12$...  # Pega el hash generado en paso 1
OPERATOR_PASSWORD_HASH=$2b$12$...  # Genera otro hash para operator
```

### 3. Integrar al Gateway

Edita `gateway.py` y agrega estas líneas:

**Imports (al inicio del archivo):**

```python
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from auth import WebAuthManager
from web_routes import WebAdminRoutes
```

**En el `__init__` de `FastMCPGateway`:**

```python
def __init__(self, config_path: str = "config.yaml"):
    # ... código existente ...

    # Agregar después de self._setup_routes():
    self.web_routes = None
    self.web_auth = None
    self.templates = None
```

**Agregar nuevo método después de `_setup_routes`:**

```python
def _setup_web_admin(self):
    """Configurar panel web de administración"""
    web_config = self.config.dict().get('web_admin', {})

    if not web_config.get('enabled', False):
        logger.info("[gateway:_setup_web_admin] - Web admin disabled")
        return

    logger.info("[gateway:_setup_web_admin] - Setting up web admin panel")

    try:
        # Montar archivos estáticos
        self.app.mount("/static", StaticFiles(directory="web/static"), name="static")

        # Configurar templates Jinja2
        self.templates = Jinja2Templates(directory="web/templates")

        # Inicializar autenticación web
        self.web_auth = WebAuthManager(web_config)

        # Inicializar y configurar rutas web
        self.web_routes = WebAdminRoutes(self)
        self.web_routes.setup(self.web_auth, self.templates)

        logger.info(f"[gateway:_setup_web_admin] - Web admin panel configured [port={web_config.get('port', 8080)}]")

    except Exception as e:
        logger.error(f"[gateway:_setup_web_admin] - Error setting up web admin [error={str(e)}]")
        raise
```

**En el método `start`, después de `await self.load_apis()`:**

```python
async def start(self):
    """Inicia el gateway"""
    try:
        # ... código existente ...
        await self.load_apis()

        # Agregar esta línea:
        self._setup_web_admin()

        # ... resto del código ...
```

### 4. Instalar Dependencias

```bash
pip install -r requirements.txt
```

### 5. Iniciar el Gateway

```bash
./start.sh
```

### 6. Acceder al Panel Web

Abre tu navegador en:

```
http://localhost:8080/admin
```

**Credenciales por defecto:**
- Usuario: `admin`
- Contraseña: la que configuraste en el paso 1

## 📚 Funcionalidades Implementadas

### ✅ Autenticación y Sesiones
- Login con usuario y contraseña
- Sesiones con JWT y cookies HttpOnly
- Roles: admin (acceso completo) y operator (solo lectura)
- Logout con limpieza de sesión

### ✅ Dashboard
- Métricas del sistema en tiempo real
- Lista de APIs activas/inactivas
- Información de equipos configurados
- Uso de CPU y memoria
- Uptime del sistema

### ✅ Gestión de APIs
- Lista de todas las APIs configuradas
- Ver detalles de cada API
- Activar/Desactivar APIs sin reiniciar
- Eliminar APIs (solo admin)
- Ver backend URL y configuración
- Indicador visual de estado (activa/inactiva)

### ✅ Gestión de Equipos
- Lista de todos los equipos
- Ver API keys (parcialmente ocultas)
- Regenerar API keys
- Eliminar equipos (solo admin)
- Ver APIs permitidas por equipo

### ✅ Métricas y Monitoreo
- Gráfico de uso de CPU en tiempo real
- Métricas por API (requests, éxito, fallos)
- Auto-refresh cada 5 segundos
- Estadísticas del sistema

### ✅ Visor de Logs
- Logs del sistema en tiempo real
- Filtrado por nivel (DEBUG, INFO, WARNING, ERROR)
- Auto-refresh configurable
- Scroll automático
- Colores por nivel de log

## 🔒 Seguridad

### Implementado
- ✅ Contraseñas hasheadas con bcrypt (12 rounds)
- ✅ Tokens JWT para sesiones
- ✅ Cookies HttpOnly
- ✅ Autenticación requerida en todas las rutas protegidas
- ✅ Roles y permisos (admin vs operator)
- ✅ Logs de auditoría para acciones administrativas

### Recomendaciones Adicionales
- 🔐 Usar HTTPS en producción
- 🔐 Habilitar `secure=True` en cookies con HTTPS
- 🔐 Implementar rate limiting en login
- 🔐 Configurar CORS apropiadamente
- 🔐 Implementar CSRF protection
- 🔐 Usar variables de entorno seguras
- 🔐 Rotar API keys periódicamente

## 🎨 Personalización

### Cambiar el Tema

Edita `config.yaml`:

```yaml
web_admin:
  ui:
    theme: "light"  # o "dark"
    company_name: "Tu Empresa"
```

### Agregar Logo

1. Coloca tu logo en `web/static/img/logo.svg`
2. Edita `config.yaml`:

```yaml
web_admin:
  ui:
    logo_url: "/static/img/logo.svg"
```

### Personalizar Estilos

Edita `web/static/css/dashboard.css` para modificar:
- Colores
- Fuentes
- Espaciados
- Animaciones

## 📊 Endpoints de la API Web

### Autenticación
- `GET /admin` - Página de login
- `POST /admin/login` - Procesar login
- `POST /admin/logout` - Cerrar sesión

### Dashboard
- `GET /admin/dashboard` - Dashboard principal

### Gestión de APIs
- `GET /admin/apis` - Página de gestión de APIs
- `GET /admin/api/apis-json` - Lista de APIs en JSON
- `POST /admin/api/apis` - Crear nueva API
- `PUT /admin/api/apis/{api_name}` - Actualizar API
- `DELETE /admin/api/apis/{api_name}` - Eliminar API
- `POST /admin/api/apis/{api_name}/toggle` - Activar/Desactivar API

### Gestión de Equipos
- `GET /admin/teams` - Página de gestión de equipos
- `GET /admin/api/teams-json` - Lista de equipos en JSON
- `POST /admin/api/teams` - Crear nuevo equipo
- `DELETE /admin/api/teams/{team_name}` - Eliminar equipo
- `POST /admin/api/teams/{team_name}/regenerate-key` - Regenerar API key

### Métricas
- `GET /admin/metrics` - Dashboard de métricas
- `GET /admin/api/metrics` - Métricas del sistema en JSON

### Logs
- `GET /admin/logs` - Visor de logs
- `GET /admin/api/logs?lines=100&level=INFO` - Logs en JSON

## 🐛 Troubleshooting

### Error: "Template not found"

**Problema:** El servidor no encuentra los templates HTML.

**Solución:**
```bash
# Verifica que la carpeta existe
ls -la web/templates/

# Debe contener: base.html, login.html, dashboard.html, etc.
```

### Error: "Static files not found"

**Problema:** Los archivos CSS/JS no cargan.

**Solución:**
```bash
# Verifica que la carpeta existe
ls -la web/static/css/
ls -la web/static/js/

# Verifica permisos
chmod -R 755 web/static/
```

### Error: "Invalid credentials"

**Problema:** Las credenciales no funcionan.

**Solución:**
```bash
# 1. Regenera el hash
python create_admin.py --interactive

# 2. Verifica que el hash está en .env
cat .env | grep ADMIN_PASSWORD_HASH

# 3. Verifica que el .env se está cargando
# Debe estar en la raíz del proyecto
```

### Error: "Web admin disabled"

**Problema:** El panel web no inicia.

**Solución:**
```yaml
# Verifica config.yaml
web_admin:
  enabled: true  # Debe ser true
```

### Error: "ModuleNotFoundError: No module named 'auth'"

**Problema:** Python no encuentra los módulos.

**Solución:**
```bash
# Verifica que los archivos existen en la raíz
ls -la auth.py web_models.py web_routes.py

# Reinstala dependencias
pip install -r requirements.txt
```

## 🔄 Próximas Mejoras

### Funcionalidades Pendientes
- [ ] Formulario visual para crear/editar APIs
- [ ] Editor de especificaciones OpenAPI integrado
- [ ] Validación de especificaciones OpenAPI
- [ ] Gráficos más detallados de métricas
- [ ] Webhooks para notificaciones
- [ ] Exportar configuración a YAML/JSON
- [ ] Importar APIs desde URL
- [ ] Tests automatizados
- [ ] Websockets para logs en tiempo real
- [ ] Búsqueda en logs
- [ ] Filtros avanzados en tablas
- [ ] Paginación en tablas grandes

### Mejoras de Seguridad
- [ ] Rate limiting en login
- [ ] CSRF protection
- [ ] Autenticación de dos factores (2FA)
- [ ] SSO con OAuth2/OIDC
- [ ] Logs de auditoría más detallados
- [ ] Rotación automática de tokens

## 📞 Soporte

### Problemas Comunes

1. **El panel web no carga**
   - Verifica que el puerto 8080 no esté ocupado
   - Verifica los logs del gateway
   - Asegúrate de que `web_admin.enabled = true`

2. **No puedo hacer login**
   - Regenera el hash de contraseña
   - Verifica que el hash está en `.env`
   - Revisa los logs para ver el error específico

3. **Los cambios no se guardan**
   - Verifica permisos de escritura en `config.yaml`
   - Revisa los logs para ver errores
   - Asegúrate de que eres admin (no operator)

## 📄 Licencia

MIT License - Este panel web es parte del FastMCP Gateway

---

**¿Preguntas?** Consulta `GATEWAY_WEB_INTEGRATION.md` para más detalles técnicos.

**¿Encontraste un bug?** Abre un issue con los detalles y logs relevantes.
