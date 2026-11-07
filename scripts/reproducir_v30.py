#!/usr/bin/env python3
"""Recalcula los resultados computacionales publicados en la tesis de Samuel V30."""

import argparse
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import statistics
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent.parent
REPRO = ROOT / "reproducibilidad" / "v30"
HISTORICAL_HASHES = {
    "S0.csv": "dcbc02f277ef5fdf43be97cc9c9bbdc391deafc9",
    "S1.csv": "33d3ada2336cd156fb4e1d0b285d0aac51acf02d",
    "S2.csv": "bf5a7775fa4fc8488954490413e7794a20ebf25c",
    "tabla_bench_fase2.csv": "1262650707d411e07ce3b819ac96a4d3943f5100",
}


def read_csv(data):
    return list(csv.DictReader(data.decode("utf-8").splitlines()))


def historical_tables():
    originals = {}
    for filename, expected in HISTORICAL_HASHES.items():
        contents = (ROOT / "results" / filename).read_bytes()
        git_header = f"blob {len(contents)}".encode("ascii") + b"\0"
        if hashlib.sha1(git_header + contents).hexdigest() != expected:
            raise ValueError(f"{filename} difiere del objeto Git citado en el Anexo 5.")
        originals[filename] = read_csv(contents)

    rows = []
    last_rows = []
    for source, thesis in (("S0", "R0"), ("S1", "R1"), ("S2", "R2")):
        records = originals[f"{source}.csv"]
        if len(records) != 4 or any(row["scenario"] != source for row in records):
            raise ValueError(f"{source}.csv debe contener cuatro filas de su escenario.")
        last_rows.append(records[3])
        rows.extend(
            {"escenario_tesis": thesis, "fila_datos": index, **record}
            for index, record in enumerate(records, start=1)
        )
    if originals["tabla_bench_fase2.csv"] != last_rows:
        raise ValueError("La tabla histórica de resumen difiere de las cuartas filas.")
    return rows, [row for row in rows if row["fila_datos"] == 3]


def pilot_summary(sent, received, cut, target):
    start = cut["orden_inicio_ns"]
    end = cut["orden_fin_ns"]
    window_ns = target["ventana_post_s"] * 1_000_000_000
    receive_time = {}
    for seq, instant in received:
        receive_time.setdefault(seq, instant)
    before = [(seq, time) for seq, time in sent if time < start]
    post = [(seq, time) for seq, time in sent if start <= time < start + window_ns]
    lost = [(seq, time) for seq, time in post if seq not in receive_time]
    delivered = {seq for seq, _ in post if seq in receive_time}
    recovery = None
    interval = None
    if lost:
        first, first_time = lost[0]
        sustained = target["retorno_consecutivos"]
        recovery = next(
            (seq for seq, _ in post
             if seq > first and all(index in delivered for index in range(seq, seq + sustained))),
            None,
        )
        if recovery is not None:
            interval = round((receive_time[recovery] - first_time) / 1_000_000, 3)

    intervals = [(right[1] - left[1]) / 1_000_000 for left, right in zip(sent, sent[1:])]
    return {
        "cadencia_mediana_ms": round(statistics.median(intervals), 3),
        "paquetes_antes": len(before),
        "perdidos_antes": sum(seq not in receive_time for seq, _ in before),
        "paquetes_ventana_post": len(post),
        "perdidos_ventana_post": len(lost),
        "duracion_orden_corte_ms": round((end - start) / 1_000_000, 3),
        "interrupcion_ms": interval,
        "secuencia_retorno": recovery,
    }


def pilot_results():
    package = REPRO / "Piloto_HE3_Samuel_WSL.zip"
    expected, filename = package.with_suffix(".sha256").read_text(encoding="utf-8").split()
    if filename != package.name or hashlib.sha256(package.read_bytes()).hexdigest() != expected:
        raise ValueError("El paquete del piloto difiere del manifiesto SHA-256.")
    with ZipFile(package) as evidence:
        comparative = read_csv(evidence.read("resumen_comparativo.csv"))
        for row in comparative:
            scenario = row["corrida"]
            folder = f"datos/{scenario}"
            cuts = json.loads(evidence.read(f"{folder}/corte.json"))
            reference = json.loads(evidence.read(f"{folder}/resumen.json"))
            packet_records = []
            for name in ("envios", "recepciones"):
                packet_records.append([
                    (int(packet["seq"]), int(packet["monotonic_ns"]))
                    for packet in read_csv(evidence.read(f"{folder}/{name}.csv"))
                ])
            recomputed = pilot_summary(*packet_records, cuts, reference)
            for key, value in recomputed.items():
                if reference[key] != value or row[key] != ("" if value is None else str(value)):
                    raise ValueError(f"{scenario}: el valor recalculado de {key} difiere del archivo.")
            row["recibidos_ventana_post"] = (
                recomputed["paquetes_ventana_post"] - recomputed["perdidos_ventana_post"]
            )
    return comparative


def energy_results(inputs):
    power = Decimal(inputs["carga_ti_kw"])
    hours = inputs["horas_anuales"]
    tariff = Decimal(inputs["tarifa_usd_kwh"])
    baseline_pue = Decimal(inputs["escenarios"][0]["pue_supuesto"])
    rows = []
    for scenario in inputs["escenarios"]:
        pue = Decimal(scenario["pue_supuesto"])
        availability = Decimal(scenario["disponibilidad_supuesta_pct"])
        energy = pue * power * hours
        rows.append({
            **scenario,
            "carga_ti_kw": power,
            "carga_no_ti_kw": f"{power * (pue - 1):.3f}",
            "carga_total_kw": f"{power * pue:.3f}",
            "dcie": f"{1 / pue:.3f}",
            "energia_kwh_anual": f"{energy:.2f}",
            "costo_usd_anual": f"{energy * tariff:.2f}",
            "reduccion_relativa_pct": f"{(1 - pue / baseline_pue) * 100:.2f}",
            "indisponibilidad_min_anual": f"{hours * 60 * (1 - availability / 100):.1f}",
        })
    return rows


def present_value(cash, rate):
    return sum(amount / (1 + rate) ** year for year, amount in enumerate(cash))


def return_rate(cash):
    lower, upper = Decimal(0), Decimal(1)
    if present_value(cash, lower) < 0 or present_value(cash, upper) > 0:
        raise ValueError("El flujo queda fuera del intervalo de búsqueda de la TIR (0 a 100 %).")
    for _ in range(64):
        midpoint = (lower + upper) / 2
        if present_value(cash, midpoint) > 0:
            lower = midpoint
        else:
            upper = midpoint
    return (lower + upper) / 2


def payback(cash):
    cumulative = cash[0]
    for year, amount in enumerate(cash[1:], start=1):
        if cumulative + amount >= 0:
            return Decimal(year - 1) - cumulative / amount
        cumulative += amount
    return None


def financial_results(inputs):
    initial_benefit = sum(
        row["tco_anual_usd"] * Decimal(row["reduccion_supuesta"]) for row in inputs["perfiles"]
    ) * Decimal(inputs["tipo_cambio_pen_por_usd"])
    growth = Decimal(inputs["crecimiento_anual"])
    rate = Decimal(inputs["tasa_descuento"])
    years = range(1, inputs["horizonte_anios"] + 1)
    costs = [Decimal(inputs["capex_pen"])] + [
        Decimal(inputs["reposiciones_pen"].get(str(year), 0)) for year in years
    ]
    results = []
    annual = []
    for name, factor in inputs["factores_beneficio"].items():
        benefits = [Decimal(0)] + [
            initial_benefit * Decimal(factor) * (1 + growth) ** (year - 1) for year in years
        ]
        flows = [income - cost for income, cost in zip(benefits, costs)]
        discounted = [value / (1 + rate) ** year for year, value in enumerate(flows)]
        simple_payback, discounted_payback = payback(flows), payback(discounted)
        results.append({
            "escenario": name,
            "beneficio_inicial_pen": f"{benefits[1]:.2f}",
            "van_pen": f"{sum(discounted):.2f}",
            "tir_pct": f"{return_rate(flows) * 100:.2f}",
            "beneficio_costo": f"{present_value(benefits, rate) / present_value(costs, rate):.2f}",
            "recuperacion_simple_anios": "" if simple_payback is None else f"{simple_payback:.2f}",
            "recuperacion_descontada_anios": "" if discounted_payback is None else f"{discounted_payback:.2f}",
        })
        if name == "Base":
            annual = [
                {"anio": year, "beneficio_pen": f"{income:.2f}",
                 "costo_pen": f"{cost:.2f}", "flujo_neto_pen": f"{net:.2f}"}
                for year, (income, cost, net) in enumerate(zip(benefits, costs, flows))
            ]
    return results, annual


def write_tables(output, tables):
    output.mkdir(parents=True, exist_ok=False)
    for filename, rows in tables.items():
        with (output / filename).open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, help="Directorio nuevo para exportar las tablas CSV.")
    args = parser.parse_args()
    historical, selected = historical_tables()
    pilot = pilot_results()
    inputs = json.loads((REPRO / "escenarios.json").read_text(encoding="utf-8"))
    energy = energy_results(inputs["energia"])
    financial, cashflow = financial_results(inputs["finanzas"])
    if args.salida:
        write_tables(args.salida, {
            "tablas_XVIII_XX_red_historica.csv": historical,
            "tabla_XXI_fila_3.csv": selected,
            "piloto_A1_B1_verificado.csv": pilot,
            "tablas_XXIII_A19_1_escenarios.csv": energy,
            "tabla_XXXI_flujo_base.csv": cashflow,
            "tablas_XXXII_XXXIII_finanzas.csv": financial,
        })
    print("R0–R2: 12 filas verificadas contra los objetos Git citados.")
    for row in pilot:
        print(f"{row['corrida']}: {row['recibidos_ventana_post']}/{row['paquetes_ventana_post']} "
              "datagramas recibidos. Trazas y resumen coinciden.")
    base = next(row for row in financial if row["escenario"] == "Base")
    print(f"E0 → E2: reducción calculada de {energy[-1]['reduccion_relativa_pct']} %.")
    print(f"Flujo base: VAN S/ {base['van_pen']} y TIR {base['tir_pct']} %.")


if __name__ == "__main__":
    main()
