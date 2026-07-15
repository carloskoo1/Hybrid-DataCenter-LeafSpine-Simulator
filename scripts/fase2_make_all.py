#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Generación consolidada de tablas y figuras para los escenarios S0, S1 y S2.
Los archivos de entrada y salida se administran en la carpeta results/
ubicada en la raíz del repositorio.
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = PROJECT_ROOT / "results"
SCENARIOS = ["S0", "S1", "S2"]


def load_summary():
    """Carga el registro resumen de cada escenario."""

    rows = []

    for scenario in SCENARIOS:
        csv_path = RESULTS_DIR / f"{scenario}.csv"

        if not csv_path.is_file():
            print(f"[WARN] No se encontró {csv_path}")
            rows.append({"scenario": scenario})
            continue

        try:
            dataframe = pd.read_csv(csv_path)

            if dataframe.empty:
                print(f"[WARN] El archivo {csv_path} está vacío")
                rows.append({"scenario": scenario})
                continue

            row = dataframe.iloc[0].to_dict()
            row["scenario"] = scenario
            rows.append(row)

        except Exception as error:
            print(f"[WARN] No se pudo leer {csv_path}: {error}")
            rows.append({"scenario": scenario})

    return pd.DataFrame(rows)


def all_values_are_nan(values):
    """Comprueba si una serie contiene únicamente valores ausentes."""

    return all(pd.isna(value) for value in values)


def plot_bar(summary, metric, filename, ylabel):
    """Genera un gráfico de barras para una métrica determinada."""

    values = []

    for scenario in SCENARIOS:
        row = summary.loc[summary["scenario"] == scenario]

        if row.empty or metric not in summary.columns:
            values.append(np.nan)
            continue

        value = row.iloc[0][metric]
        values.append(float(value) if not pd.isna(value) else np.nan)

    output_path = RESULTS_DIR / filename

    if all_values_are_nan(values):
        print(
            f"[WARN] Todos los valores de {metric} son NaN. "
            f"Se genera una figura informativa."
        )

        figure = plt.figure(figsize=(5, 3))
        plt.text(
            0.5,
            0.5,
            f"{metric}: sin datos",
            horizontalalignment="center",
            verticalalignment="center",
        )
        plt.axis("off")
        figure.savefig(output_path, bbox_inches="tight", dpi=140)
        plt.close(figure)
        return

    figure = plt.figure(figsize=(6, 4))

    plotted_values = [
        0 if pd.isna(value) else value
        for value in values
    ]

    plt.bar(SCENARIOS, plotted_values)
    plt.ylabel(ylabel)
    plt.title(filename.replace(".png", ""))

    for position, value in enumerate(values):
        label = "NaN" if pd.isna(value) else f"{value:.2f}"
        height = 0 if pd.isna(value) else value

        plt.text(
            position,
            height,
            label,
            horizontalalignment="center",
            verticalalignment="bottom",
            fontsize=8,
        )

    figure.tight_layout()
    figure.savefig(output_path, dpi=140)
    plt.close(figure)


def main():
    """Genera la tabla consolidada y las figuras de desempeño."""

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    summary = load_summary()

    print("=== Resumen por escenario ===")

    for _, row in summary.iterrows():
        record = {
            key: (
                None
                if not isinstance(value, str) and pd.isna(value)
                else value
            )
            for key, value in row.to_dict().items()
        }

        print(row["scenario"], record)

    table_path = RESULTS_DIR / "tabla_bench_fase2.csv"
    summary.to_csv(table_path, index=False)

    plot_bar(
        summary,
        "p50_ms",
        "Fig_B1_rtt_p50.png",
        "RTT p50 [ms]",
    )

    plot_bar(
        summary,
        "p95_ms",
        "Fig_B1_rtt_p95.png",
        "RTT p95 [ms]",
    )

    plot_bar(
        summary,
        "loss_pct",
        "Fig_B1_perdida.png",
        "Pérdida [%]",
    )

    plot_bar(
        summary,
        "t_failover_s",
        "Fig_B2_failover.png",
        "Recuperación [s]",
    )

    plot_bar(
        summary,
        "tput_mbps",
        "Fig_B2_throughput.png",
        "Throughput [Mbps]",
    )

    print(f"[OK] Tabla generada: {table_path}")
    print(f"[OK] Figuras generadas en: {RESULTS_DIR}")


if __name__ == "__main__":
    main()
