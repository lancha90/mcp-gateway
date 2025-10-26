#!/bin/bash

# FastMCP Gateway - Start Script
# Script de inicio rápido para el gateway

set -e

# Colores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Banner
echo -e "${BLUE}"
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║            FastMCP Gateway - Quick Start                     ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# 1. Verificar Python 3.9+
echo -e "${BLUE}[1/7]${NC} Verificando versión de Python..."

if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python 3 no está instalado${NC}"
    echo "Por favor instala Python 3.9 o superior: https://www.python.org/downloads/"
    exit 1
fi

PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
REQUIRED_VERSION="3.9"

if [ "$(printf '%s\n' "$REQUIRED_VERSION" "$PYTHON_VERSION" | sort -V | head -n1)" != "$REQUIRED_VERSION" ]; then
    echo -e "${RED}❌ Python $PYTHON_VERSION detectado. Se requiere Python $REQUIRED_VERSION o superior${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Python $PYTHON_VERSION detectado${NC}"

# 2. Crear virtualenv si no existe
echo -e "${BLUE}[2/7]${NC} Configurando entorno virtual..."

if [ ! -d "venv" ]; then
    echo "Creando nuevo entorno virtual..."
    python3 -m venv venv
    echo -e "${GREEN}✓ Entorno virtual creado${NC}"
else
    echo -e "${GREEN}✓ Entorno virtual encontrado${NC}"
fi

# 3. Activar virtualenv
echo -e "${BLUE}[3/7]${NC} Activando entorno virtual..."

source venv/bin/activate

echo -e "${GREEN}✓ Entorno virtual activado${NC}"

# 4. Instalar/actualizar requirements
echo -e "${BLUE}[4/7]${NC} Instalando dependencias..."

if [ -f "requirements.txt" ]; then
    pip install --upgrade pip -q
    pip install -r requirements.txt -q
    echo -e "${GREEN}✓ Dependencias instaladas${NC}"
else
    echo -e "${RED}❌ requirements.txt no encontrado${NC}"
    exit 1
fi

# 5. Verificar config.yaml
echo -e "${BLUE}[5/7]${NC} Verificando configuración..."

if [ ! -f "config.yaml" ]; then
    echo -e "${RED}❌ config.yaml no encontrado${NC}"
    echo "Por favor crea config.yaml basándote en el template de ejemplo"
    exit 1
fi

echo -e "${GREEN}✓ config.yaml encontrado${NC}"

# 6. Cargar .env si existe
echo -e "${BLUE}[6/7]${NC} Cargando variables de entorno..."

if [ -f ".env" ]; then
    export $(cat .env | grep -v '^#' | xargs)
    echo -e "${GREEN}✓ Variables de entorno cargadas desde .env${NC}"
else
    echo -e "${YELLOW}⚠ Archivo .env no encontrado${NC}"
    echo "Considera copiar .env.example a .env y configurar tus variables:"
    echo "  cp .env.example .env"
fi

# 7. Ejecutar gateway
echo -e "${BLUE}[7/7]${NC} Iniciando FastMCP Gateway..."
echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}🚀 Iniciando servidor...${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# Ejecutar con manejo de señales
python gateway.py

# Cleanup al salir
deactivate 2>/dev/null || true
