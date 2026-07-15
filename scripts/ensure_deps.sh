#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "[*] Verificando dependencias para Ubuntu/Debian..."

MISSING_PACKAGES=()

if ! command -v iperf3 >/dev/null 2>&1; then
    MISSING_PACKAGES+=("iperf3")
fi

if ! command -v mn >/dev/null 2>&1; then
    MISSING_PACKAGES+=("mininet")
fi

if ! command -v ovs-vsctl >/dev/null 2>&1; then
    MISSING_PACKAGES+=("openvswitch-switch")
fi

if ! python3 -m pip --version >/dev/null 2>&1; then
    MISSING_PACKAGES+=("python3-pip")
fi

if [ "${#MISSING_PACKAGES[@]}" -gt 0 ]; then
    echo "[*] Instalando paquetes del sistema:"
    printf '    - %s\n' "${MISSING_PACKAGES[@]}"

    sudo apt-get update
    sudo apt-get install -y "${MISSING_PACKAGES[@]}"
else
    echo "[OK] Dependencias del sistema disponibles."
fi

echo "[*] Instalando o verificando dependencias Python..."
python3 -m pip install --user -r "$PROJECT_ROOT/requirements.txt"

echo "[*] Comprobando módulos Python..."
python3 -c "import numpy, pandas, matplotlib, mininet"

echo "[OK] Dependencias listas."
