#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

DUR="${DUR:-30}"
PAR="${PAR:-4}"
MODE="${MODE:-stp}"
LOSS_LS="${LOSS_LS:-0.2}"

RUN_ROOT="${RUN_ROOT:-$PROJECT_ROOT}"
mkdir -p "$RUN_ROOT"
RUN_ROOT="$(cd "$RUN_ROOT" && pwd)"
RESULTS_DIR="$RUN_ROOT/results"
LOG_DIR="$RESULTS_DIR/logs"

mkdir -p "$RESULTS_DIR"
mkdir -p "$LOG_DIR"

cd "$RUN_ROOT"

echo "=============================================="
echo "Hybrid Data Center Leaf-Spine Simulator"
echo "=============================================="
echo "Modo L2                 : $MODE"
echo "Duración iperf3         : $DUR s"
echo "Flujos TCP paralelos    : $PAR"
echo "Pérdida leaf-spine      : $LOSS_LS %"
echo "Directorio de resultados: $RESULTS_DIR"
echo

echo "[1/3] Limpiando el entorno Mininet/OVS..."
"$SCRIPT_DIR/cleanup.sh"

echo
echo "[2/3] Ejecutando los escenarios S0, S1 y S2..."

sudo env PYTHONUNBUFFERED=1 python3 "$SCRIPT_DIR/dc_sim_fase2.py" \
    --mode "$MODE" \
    --all \
    --dur "$DUR" \
    --par "$PAR" \
    --loss-ls "$LOSS_LS" \
    | tee "$LOG_DIR/run_all.log"

echo
echo "[3/3] Realizando limpieza final..."
"$SCRIPT_DIR/cleanup.sh"

# Restaurar la propiedad de los resultados al usuario que ejecutó el script.
sudo chown -R "$(id -un)":"$(id -gn)" "$RESULTS_DIR"

echo
echo "Archivos CSV:"
ls -lh "$RESULTS_DIR"/S*.csv 2>/dev/null || true

echo
echo "Tabla consolidada:"
ls -lh "$RESULTS_DIR"/tabla_bench_fase2.csv 2>/dev/null || true

echo
echo "Figuras:"
ls -lh "$RESULTS_DIR"/Fig_B*.png 2>/dev/null || true

echo
echo "[OK] Pipeline finalizado."
