# FastMCP Gateway - Dockerfile
# Imagen optimizada para producción

FROM python:3.11-slim

# Metadata
LABEL maintainer="FastMCP Gateway"
LABEL description="Enterprise API to MCP Server Gateway"

# Variables de entorno
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Crear directorio de trabajo
WORKDIR /app

# Instalar dependencias del sistema (si son necesarias)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements primero (mejor cache de Docker)
COPY requirements.txt .

# Instalar dependencias de Python
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código de la aplicación
COPY gateway.py .

# Crear directorios necesarios
RUN mkdir -p /app/specs /app/logs

# Exponer puertos
# 4000: API del gateway
# 9090: Métricas Prometheus
EXPOSE 4000 9090

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:4000/health || exit 1

# Comando por defecto
CMD ["python", "gateway.py"]
