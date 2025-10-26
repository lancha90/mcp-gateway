/**
 * FastMCP Gateway - Dashboard JavaScript
 * Utilidades globales y funciones comunes
 */

// ============================================================================
// TOAST NOTIFICATIONS
// ============================================================================

function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    const colors = {
        info: 'bg-blue-600',
        success: 'bg-green-600',
        error: 'bg-red-600',
        warning: 'bg-yellow-600'
    };

    const icons = {
        info: 'fa-info-circle',
        success: 'fa-check-circle',
        error: 'fa-exclamation-circle',
        warning: 'fa-exclamation-triangle'
    };

    toast.className = `${colors[type]} text-white px-6 py-3 rounded-lg shadow-lg mb-2 flex items-center space-x-3 animate-slide-in`;
    toast.innerHTML = `
        <i class="fas ${icons[type]}"></i>
        <span>${message}</span>
    `;

    const container = document.getElementById('toast-container');
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// ============================================================================
// API FETCH WRAPPER
// ============================================================================

async function apiFetch(url, options = {}) {
    try {
        const response = await fetch(url, {
            ...options,
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            credentials: 'same-origin'
        });

        if (!response.ok) {
            let errorMessage = 'Error en la petición';
            try {
                const error = await response.json();
                errorMessage = error.detail || error.message || errorMessage;
            } catch (e) {
                errorMessage = `HTTP ${response.status}: ${response.statusText}`;
            }
            throw new Error(errorMessage);
        }

        const contentType = response.headers.get('content-type');
        if (contentType && contentType.includes('application/json')) {
            return await response.json();
        }

        return await response.text();
    } catch (error) {
        showToast(error.message, 'error');
        throw error;
    }
}

// ============================================================================
// CONFIRMATION DIALOG
// ============================================================================

function confirmAction(message) {
    return confirm(message);
}

// ============================================================================
// DATE/TIME FORMATTING
// ============================================================================

function formatDate(dateString) {
    if (!dateString) return 'N/A';

    const date = new Date(dateString);
    const options = {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    };

    return date.toLocaleDateString('es-ES', options);
}

function formatRelativeTime(dateString) {
    if (!dateString) return 'N/A';

    const date = new Date(dateString);
    const now = new Date();
    const diff = now - date;

    const seconds = Math.floor(diff / 1000);
    const minutes = Math.floor(seconds / 60);
    const hours = Math.floor(minutes / 60);
    const days = Math.floor(hours / 24);

    if (days > 0) return `hace ${days} día${days > 1 ? 's' : ''}`;
    if (hours > 0) return `hace ${hours} hora${hours > 1 ? 's' : ''}`;
    if (minutes > 0) return `hace ${minutes} minuto${minutes > 1 ? 's' : ''}`;
    return `hace ${seconds} segundo${seconds !== 1 ? 's' : ''}`;
}

// ============================================================================
// NUMBER FORMATTING
// ============================================================================

function formatNumber(num) {
    if (typeof num !== 'number') return num;
    return num.toLocaleString('es-ES');
}

function formatBytes(bytes) {
    if (bytes === 0) return '0 Bytes';

    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));

    return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + ' ' + sizes[i];
}

// ============================================================================
// THEME TOGGLE
// ============================================================================

function toggleTheme() {
    const html = document.documentElement;
    const currentTheme = html.getAttribute('data-theme');
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';

    html.setAttribute('data-theme', newTheme);
    localStorage.setItem('theme', newTheme);

    showToast(`Tema ${newTheme === 'dark' ? 'oscuro' : 'claro'} activado`, 'info');
}

// Cargar tema guardado
document.addEventListener('DOMContentLoaded', () => {
    const savedTheme = localStorage.getItem('theme') || 'dark';
    document.documentElement.setAttribute('data-theme', savedTheme);
});

// ============================================================================
// DASHBOARD DATA (Alpine.js component)
// ============================================================================

function dashboardData() {
    return {
        loading: true,
        metrics: {},

        async init() {
            await this.loadMetrics();
            this.loading = false;
        },

        async loadMetrics() {
            // Implementado en cada página específica
        }
    };
}

// ============================================================================
// COPY TO CLIPBOARD
// ============================================================================

async function copyToClipboard(text) {
    try {
        await navigator.clipboard.writeText(text);
        showToast('Copiado al portapapeles', 'success');
    } catch (error) {
        showToast('Error al copiar', 'error');
    }
}

// ============================================================================
// LOADING SPINNER
// ============================================================================

function showLoading() {
    const spinner = document.createElement('div');
    spinner.id = 'loading-spinner';
    spinner.className = 'fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50';
    spinner.innerHTML = `
        <div class="bg-gray-800 rounded-lg p-8 flex flex-col items-center space-y-4">
            <div class="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500"></div>
            <p class="text-white">Cargando...</p>
        </div>
    `;
    document.body.appendChild(spinner);
}

function hideLoading() {
    const spinner = document.getElementById('loading-spinner');
    if (spinner) {
        spinner.remove();
    }
}

// ============================================================================
// AUTO-SAVE INDICATOR
// ============================================================================

function showSaveIndicator(status = 'saving') {
    const indicator = document.getElementById('save-indicator') || (() => {
        const el = document.createElement('div');
        el.id = 'save-indicator';
        el.className = 'fixed top-4 right-4 px-4 py-2 rounded-lg shadow-lg z-50';
        document.body.appendChild(el);
        return el;
    })();

    const states = {
        saving: { class: 'bg-blue-600', text: 'Guardando...', icon: 'fa-spinner fa-spin' },
        saved: { class: 'bg-green-600', text: 'Guardado', icon: 'fa-check' },
        error: { class: 'bg-red-600', text: 'Error al guardar', icon: 'fa-exclamation' }
    };

    const state = states[status];
    indicator.className = `fixed top-4 right-4 px-4 py-2 rounded-lg shadow-lg z-50 ${state.class} text-white flex items-center space-x-2`;
    indicator.innerHTML = `
        <i class="fas ${state.icon}"></i>
        <span>${state.text}</span>
    `;

    if (status !== 'saving') {
        setTimeout(() => {
            indicator.style.opacity = '0';
            setTimeout(() => indicator.remove(), 300);
        }, 2000);
    }
}

// ============================================================================
// SEARCH/FILTER UTILITIES
// ============================================================================

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// ============================================================================
// EXPORT UTILITIES
// ============================================================================

function exportToJSON(data, filename) {
    const json = JSON.stringify(data, null, 2);
    const blob = new Blob([json], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
}

function exportToCSV(data, filename) {
    if (!data || data.length === 0) return;

    const headers = Object.keys(data[0]);
    const csv = [
        headers.join(','),
        ...data.map(row => headers.map(field => JSON.stringify(row[field] || '')).join(','))
    ].join('\n');

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
}

// ============================================================================
// KEYBOARD SHORTCUTS
// ============================================================================

document.addEventListener('keydown', (e) => {
    // Ctrl/Cmd + K: Quick search
    if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        const searchInput = document.querySelector('input[type="search"]');
        if (searchInput) searchInput.focus();
    }

    // Escape: Close modals
    if (e.key === 'Escape') {
        const modals = document.querySelectorAll('[x-show="showModal"]');
        modals.forEach(modal => {
            if (modal.__x) {
                modal.__x.$data.showModal = false;
            }
        });
    }
});

console.log('FastMCP Gateway Dashboard v1.0 loaded');
