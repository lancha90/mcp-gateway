# Integración del Panel Web al FastMCP Gateway

Este documento explica cómo integrar el panel web de administración al gateway existente.

## 📦 Archivos Creados

- ✅ `auth.py` - Sistema de autenticación con bcrypt y JWT
- ✅ `models.py` - Modelos Pydantic para la API web
- ✅ `web_routes.py` - Todas las rutas del panel web
- ✅ `create_admin.py` - Script para generar hashes de contraseña
- ✅ `config.yaml` - Actualizado con sección `web_admin`
- ⏳ Templates HTML (crear siguiendo ejemplos abajo)
- ⏳ Archivos JavaScript (crear siguiendo ejemplos abajo)
- ⏳ Archivos CSS (crear siguiendo ejemplos abajo)

## 🔧 Paso 1: Modificar gateway.py

Agregar las siguientes importaciones al inicio de `gateway.py`:

```python
# Importaciones existentes...
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# Nuevas importaciones
from auth import WebAuthManager
from web_routes import WebAdminRoutes
```

En el método `__init__` de la clase `FastMCPGateway`, agregar después de `self._setup_routes()`:

```python
# En __init__ después de self._setup_routes():
self.web_routes = None
self.web_auth = None
self.templates = None
```

Agregar un nuevo método `_setup_web_admin` después de `_setup_routes`:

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

En el método `start`, después de `await self.load_apis()`, agregar:

```python
# En start() después de await self.load_apis():
self._setup_web_admin()
```

## 🔧 Paso 2: Configurar Variables de Entorno

Actualizar `.env`:

```bash
# Variables existentes...

# Web Admin
WEB_SESSION_SECRET=tu-clave-secreta-muy-larga-y-aleatoria-cambiala
ADMIN_PASSWORD_HASH=$2b$12$...  # Generar con create_admin.py
OPERATOR_PASSWORD_HASH=$2b$12$...  # Generar con create_admin.py
```

Generar hashes de contraseña:

```bash
# Para admin
python create_admin.py --interactive

# O directamente
python create_admin.py mi-contraseña-segura
```

Copiar el hash generado a tu archivo `.env`.

## 🎨 Paso 3: Crear Templates HTML

### web/templates/base.html

```html
<!DOCTYPE html>
<html lang="es" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}FastMCP Gateway Admin{% endblock %}</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <script defer src="https://cdn.jsdelivr.net/npm/alpinejs@3.x.x/dist/cdn.min.js"></script>
    <link rel="stylesheet" href="/static/css/dashboard.css">
</head>
<body class="bg-gray-900 text-gray-100">
    {% if user %}
    <aside class="fixed left-0 top-0 h-full w-64 bg-gray-800 shadow-lg border-r border-gray-700 z-40">
        <div class="p-6 border-b border-gray-700">
            <h2 class="text-xl font-bold text-blue-400">{{ ui_config.company_name or "FastMCP Gateway" }}</h2>
        </div>
        <nav class="p-4 space-y-2">
            <a href="/admin/dashboard" class="flex items-center px-4 py-3 rounded-lg hover:bg-gray-700 transition">
                <i class="fas fa-home mr-3"></i> Dashboard
            </a>
            <a href="/admin/apis" class="flex items-center px-4 py-3 rounded-lg hover:bg-gray-700 transition">
                <i class="fas fa-plug mr-3"></i> APIs
            </a>
            <a href="/admin/teams" class="flex items-center px-4 py-3 rounded-lg hover:bg-gray-700 transition">
                <i class="fas fa-users mr-3"></i> Equipos
            </a>
            <a href="/admin/metrics" class="flex items-center px-4 py-3 rounded-lg hover:bg-gray-700 transition">
                <i class="fas fa-chart-line mr-3"></i> Métricas
            </a>
            <a href="/admin/logs" class="flex items-center px-4 py-3 rounded-lg hover:bg-gray-700 transition">
                <i class="fas fa-file-alt mr-3"></i> Logs
            </a>
        </nav>
        <div class="absolute bottom-0 w-full p-4 border-t border-gray-700">
            <div class="flex items-center justify-between">
                <div class="flex items-center">
                    <div class="w-8 h-8 bg-blue-500 rounded-full flex items-center justify-center">
                        <span class="text-sm font-bold">{{ user.username[0].upper() }}</span>
                    </div>
                    <div class="ml-3">
                        <p class="text-sm font-medium">{{ user.username }}</p>
                        <p class="text-xs text-gray-400">{{ user.role }}</p>
                    </div>
                </div>
                <form action="/admin/logout" method="POST" onsubmit="return confirm('¿Cerrar sesión?');">
                    <button type="submit" class="text-gray-400 hover:text-white">
                        <i class="fas fa-sign-out-alt"></i>
                    </button>
                </form>
            </div>
        </div>
    </aside>
    <main class="ml-64 min-h-screen">
        <nav class="bg-gray-800 border-b border-gray-700 px-6 py-4">
            <div class="flex items-center justify-between">
                <div>
                    <h1 class="text-xl font-semibold">{% block page_title %}{% endblock %}</h1>
                </div>
                <div class="flex items-center space-x-4">
                    <span class="text-sm text-gray-400">{{ user.email }}</span>
                </div>
            </div>
        </nav>
        <div class="p-6">
            {% block content %}{% endblock %}
        </div>
    </main>
    {% else %}
    {% block fullscreen_content %}{% endblock %}
    {% endif %}

    <div id="toast-container" class="fixed bottom-4 right-4 z-50"></div>

    <script src="/static/js/dashboard.js"></script>
    {% block scripts %}{% endblock %}
</body>
</html>
```

### web/templates/login.html

```html
{% extends "base.html" %}
{% block title %}Login - FastMCP Gateway{% endblock %}
{% block fullscreen_content %}
<div class="min-h-screen flex items-center justify-center bg-gray-900">
    <div class="max-w-md w-full bg-gray-800 rounded-lg shadow-xl p-8 border border-gray-700">
        <div class="text-center mb-8">
            <h1 class="text-3xl font-bold text-blue-400 mb-2">FastMCP Gateway</h1>
            <p class="text-gray-400">Panel de Administración</p>
        </div>
        <form id="loginForm" class="space-y-6">
            <div>
                <label class="block text-sm font-medium mb-2">Usuario</label>
                <input type="text" name="username" required
                    class="w-full px-4 py-3 bg-gray-700 border border-gray-600 rounded-lg focus:outline-none focus:border-blue-500">
            </div>
            <div>
                <label class="block text-sm font-medium mb-2">Contraseña</label>
                <input type="password" name="password" required
                    class="w-full px-4 py-3 bg-gray-700 border border-gray-600 rounded-lg focus:outline-none focus:border-blue-500">
            </div>
            <button type="submit"
                class="w-full bg-blue-600 hover:bg-blue-700 text-white font-semibold py-3 rounded-lg transition">
                Iniciar Sesión
            </button>
        </form>
        <div id="error" class="mt-4 text-red-400 text-sm hidden"></div>
    </div>
</div>
<script>
document.getElementById('loginForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const formData = new FormData(e.target);
    try {
        const response = await fetch('/admin/login', {
            method: 'POST',
            body: formData
        });
        const data = await response.json();
        if (data.success) {
            window.location.href = data.redirect || '/admin/dashboard';
        } else {
            document.getElementById('error').textContent = data.message || 'Error de autenticación';
            document.getElementById('error').classList.remove('hidden');
        }
    } catch (error) {
        document.getElementById('error').textContent = 'Error de conexión';
        document.getElementById('error').classList.remove('hidden');
    }
});
</script>
{% endblock %}
```

### web/templates/dashboard.html

```html
{% extends "base.html" %}
{% block title %}Dashboard{% endblock %}
{% block page_title %}Dashboard{% endblock %}
{% block content %}
<div x-data="dashboardData()">
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <div class="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <div class="flex items-center justify-between">
                <div>
                    <p class="text-gray-400 text-sm">APIs Activas</p>
                    <h3 class="text-3xl font-bold mt-2">{{ metrics.active_apis }}</h3>
                </div>
                <div class="w-12 h-12 bg-blue-600 rounded-lg flex items-center justify-center">
                    <i class="fas fa-plug text-xl"></i>
                </div>
            </div>
        </div>
        <div class="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <div class="flex items-center justify-between">
                <div>
                    <p class="text-gray-400 text-sm">Equipos</p>
                    <h3 class="text-3xl font-bold mt-2">{{ metrics.total_teams }}</h3>
                </div>
                <div class="w-12 h-12 bg-green-600 rounded-lg flex items-center justify-center">
                    <i class="fas fa-users text-xl"></i>
                </div>
            </div>
        </div>
        <div class="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <div>
                <p class="text-gray-400 text-sm">CPU</p>
                <h3 class="text-3xl font-bold mt-2">{{ "%.1f"|format(metrics.cpu_percent) }}%</h3>
            </div>
        </div>
        <div class="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <div>
                <p class="text-gray-400 text-sm">Memoria</p>
                <h3 class="text-3xl font-bold mt-2">{{ "%.0f"|format(metrics.memory_usage_mb) }} MB</h3>
            </div>
        </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div class="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <h3 class="text-lg font-semibold mb-4">APIs Configuradas</h3>
            <div class="space-y-3">
                {% for api in apis %}
                <div class="flex items-center justify-between p-3 bg-gray-700 rounded-lg">
                    <div class="flex items-center">
                        <div class="w-2 h-2 rounded-full mr-3 {{ 'bg-green-500' if api.enabled else 'bg-gray-500' }}"></div>
                        <div>
                            <p class="font-medium">{{ api.display_name }}</p>
                            <p class="text-xs text-gray-400">{{ api.name }}</p>
                        </div>
                    </div>
                    <span class="text-xs px-2 py-1 rounded {{ 'bg-green-600' if api.enabled else 'bg-gray-600' }}">
                        {{ 'Activa' if api.enabled else 'Inactiva' }}
                    </span>
                </div>
                {% endfor %}
            </div>
        </div>

        <div class="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <h3 class="text-lg font-semibold mb-4">Información del Sistema</h3>
            <div class="space-y-3">
                <div class="flex justify-between">
                    <span class="text-gray-400">Uptime</span>
                    <span class="font-medium">{{ metrics.uptime_formatted }}</span>
                </div>
                <div class="flex justify-between">
                    <span class="text-gray-400">Total APIs</span>
                    <span class="font-medium">{{ metrics.total_apis }}</span>
                </div>
                <div class="flex justify-between">
                    <span class="text-gray-400">APIs Inactivas</span>
                    <span class="font-medium">{{ metrics.inactive_apis }}</span>
                </div>
                <div class="flex justify-between">
                    <span class="text-gray-400">Memoria (%)</span>
                    <span class="font-medium">{{ "%.1f"|format(metrics.memory_percent) }}%</span>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}
```

### web/templates/apis.html

```html
{% extends "base.html" %}
{% block title %}APIs{% endblock %}
{% block page_title %}Gestión de APIs{% endblock %}
{% block content %}
<div x-data="apiManager()" x-init="init()">
    <div class="flex justify-between items-center mb-6">
        <div>
            <p class="text-gray-400">Administra las APIs disponibles en el gateway</p>
        </div>
        {% if user.role == 'admin' %}
        <button @click="newAPI()" class="bg-blue-600 hover:bg-blue-700 px-4 py-2 rounded-lg transition">
            <i class="fas fa-plus mr-2"></i> Nueva API
        </button>
        {% endif %}
    </div>

    <div class="bg-gray-800 rounded-lg overflow-hidden border border-gray-700">
        <table class="w-full">
            <thead class="bg-gray-700">
                <tr>
                    <th class="px-6 py-3 text-left text-xs font-medium text-gray-300 uppercase tracking-wider">Estado</th>
                    <th class="px-6 py-3 text-left text-xs font-medium text-gray-300 uppercase tracking-wider">Nombre</th>
                    <th class="px-6 py-3 text-left text-xs font-medium text-gray-300 uppercase tracking-wider">Backend URL</th>
                    <th class="px-6 py-3 text-left text-xs font-medium text-gray-300 uppercase tracking-wider">Equipos</th>
                    <th class="px-6 py-3 text-right text-xs font-medium text-gray-300 uppercase tracking-wider">Acciones</th>
                </tr>
            </thead>
            <tbody class="divide-y divide-gray-700">
                <template x-for="api in apis" :key="api.name">
                    <tr class="hover:bg-gray-750">
                        <td class="px-6 py-4">
                            <div class="flex items-center">
                                <div class="w-3 h-3 rounded-full mr-2"
                                    :class="api.enabled ? 'bg-green-500' : 'bg-gray-500'"></div>
                                <span class="text-sm" x-text="api.enabled ? 'Activa' : 'Inactiva'"></span>
                            </div>
                        </td>
                        <td class="px-6 py-4">
                            <div>
                                <p class="font-medium" x-text="api.display_name"></p>
                                <p class="text-xs text-gray-400" x-text="api.name"></p>
                            </div>
                        </td>
                        <td class="px-6 py-4 text-sm text-gray-400" x-text="api.backend.base_url"></td>
                        <td class="px-6 py-4 text-sm">
                            <span class="text-gray-400" x-text="api.access.teams.join(', ')"></span>
                        </td>
                        <td class="px-6 py-4 text-right">
                            <button @click="toggleAPI(api.name)" class="text-blue-400 hover:text-blue-300 mr-3">
                                <i class="fas fa-power-off"></i>
                            </button>
                            {% if user.role == 'admin' %}
                            <button @click="deleteAPI(api.name)" class="text-red-400 hover:text-red-300">
                                <i class="fas fa-trash"></i>
                            </button>
                            {% endif %}
                        </td>
                    </tr>
                </template>
            </tbody>
        </table>
    </div>
</div>
{% endblock %}
```

## 📝 Paso 4: Crear Archivos JavaScript Básicos

### web/static/js/dashboard.js

```javascript
// Utilidades globales
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    const colors = {
        info: 'bg-blue-600',
        success: 'bg-green-600',
        error: 'bg-red-600',
        warning: 'bg-yellow-600'
    };
    toast.className = `${colors[type]} text-white px-6 py-3 rounded-lg shadow-lg mb-2 animate-slide-in`;
    toast.textContent = message;
    document.getElementById('toast-container').appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}

async function apiFetch(url, options = {}) {
    try {
        const response = await fetch(url, {
            ...options,
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            }
        });
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Error en la petición');
        }
        return await response.json();
    } catch (error) {
        showToast(error.message, 'error');
        throw error;
    }
}

function confirmAction(message) {
    return confirm(message);
}

function dashboardData() {
    return {
        // Datos del dashboard
    };
}
```

### web/static/js/api-manager.js

```javascript
function apiManager() {
    return {
        apis: [],
        showModal: false,

        async init() {
            await this.loadAPIs();
        },

        async loadAPIs() {
            try {
                const data = await apiFetch('/admin/api/apis-json');
                this.apis = data.apis;
            } catch (error) {
                console.error('Error loading APIs:', error);
            }
        },

        newAPI() {
            window.location.href = '/admin/apis/new';
        },

        async toggleAPI(apiName) {
            if (!confirmAction(`¿Activar/Desactivar la API '${apiName}'?`)) return;

            try {
                await apiFetch(`/admin/api/apis/${apiName}/toggle`, { method: 'POST' });
                showToast('API actualizada', 'success');
                await this.loadAPIs();
            } catch (error) {
                console.error('Error toggling API:', error);
            }
        },

        async deleteAPI(apiName) {
            if (!confirmAction(`¿Eliminar la API '${apiName}'? Esta acción no se puede deshacer.`)) return;

            try {
                await apiFetch(`/admin/api/apis/${apiName}`, { method: 'DELETE' });
                showToast('API eliminada', 'success');
                await this.loadAPIs();
            } catch (error) {
                console.error('Error deleting API:', error);
            }
        }
    };
}
```

## 🎨 Paso 5: Crear CSS Básico

### web/static/css/dashboard.css

```css
:root {
    --primary: #3b82f6;
    --secondary: #6b7280;
    --success: #10b981;
    --danger: #ef4444;
    --warning: #f59e0b;
}

.animate-slide-in {
    animation: slideIn 0.3s ease-out;
}

@keyframes slideIn {
    from {
        transform: translateX(100%);
        opacity: 0;
    }
    to {
        transform: translateX(0);
        opacity: 1;
    }
}

.bg-gray-750 {
    background-color: #2d3748;
}

/* Scrollbar custom */
::-webkit-scrollbar {
    width: 8px;
}

::-webkit-scrollbar-track {
    background: #1f2937;
}

::-webkit-scrollbar-thumb {
    background: #4b5563;
    border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
    background: #6b7280;
}
```

## 🚀 Paso 6: Probar el Sistema

1. Generar hashes de contraseña:
```bash
python create_admin.py admin123
```

2. Actualizar `.env` con los hashes generados

3. Iniciar el gateway:
```bash
./start.sh
```

4. Acceder al panel web:
```
http://localhost:8080/admin
```

5. Login con:
   - Usuario: `admin`
   - Contraseña: la que usaste en create_admin.py

## ✅ Verificación

- [ ] El panel web carga en `http://localhost:8080/admin`
- [ ] Puedes hacer login con admin
- [ ] El dashboard muestra métricas del sistema
- [ ] Puedes ver la lista de APIs
- [ ] Puedes ver la lista de equipos
- [ ] Los logs se muestran correctamente

## 📚 Próximos Pasos

1. Crear los templates restantes (teams.html, metrics.html, logs.html)
2. Implementar formularios completos para crear/editar APIs
3. Agregar validación de especificaciones OpenAPI
4. Implementar websockets para logs en tiempo real
5. Agregar gráficos de métricas con Chart.js

## 🐛 Troubleshooting

### Error: "Template not found"
Verifica que la carpeta `web/templates` existe y contiene los templates.

### Error: "Static files not found"
Verifica que la carpeta `web/static` existe y está correctamente montada.

### Error: "Invalid credentials"
Asegúrate de que los hashes de contraseña en el `.env` son correctos y que coinciden con las contraseñas que estás usando.

### Error: "Web admin disabled"
Verifica que en `config.yaml` la sección `web_admin.enabled` está en `true`.
