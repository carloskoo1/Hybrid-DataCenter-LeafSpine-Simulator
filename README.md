# Hybrid Data Center Leaf-Spine Simulator

Scientific simulation environment developed to evaluate the operational performance and resilience of a centralized-hybrid data center network architecture.

The original simulator implements a redundant Layer 2 leaf-spine topology using Mininet and Open vSwitch. The repository also includes the archived A1–B1 continuity pilot and the inputs for the thesis calculations.

## Samuel Ramos Alva thesis V30

The [reproduction guide in Spanish](reproducibilidad/v30/README.md) maps the archived CSVs and packet traces to the thesis tables and provides instructions for rerunning the two emulations. To regenerate the numerical tables with Python 3 and its standard library, run:

```bash
python3 scripts/reproducir_v30.py --salida salidas_v30
```

The verifier checks the historical Git object IDs and the A1–B1 archive's SHA-256, then recalculates packet delivery, energy and availability scenarios, and the reference cash flow. New network runs use separate output directories.

## Research context

This software was developed as computational support for the evaluation phase of a centralized-hybrid data center model for public and private institutions in Cajamarca, Peru.

## Implemented topology

```text
                 +----------+       +----------+
                 | Spine s1 |       | Spine s2 |
                 +----+-----+       +-----+----+
                      |\                 /|
                      | \               / |
                      |  \             /  |
                      |   \           /   |
                 +----+----+       +----+----+
                 | Leaf l1 |       | Leaf l2 |
                 +----+----+       +----+----+
                      |                 |
                 +----+----+       +----+----+
                 | h1 | h2 |       | h3 | h4 |
                 +---------+       +---------+
```

The topology contains:

- Two spine switches: `s1` and `s2`.
- Two leaf switches: `l1` and `l2`.
- Four hosts: `h1`, `h2`, `h3` and `h4`.
- Redundant leaf-spine connections.
- Open vSwitch bridges operating autonomously at Layer 2.
- Spanning Tree Protocol for loop prevention and path reconvergence.

## Evaluated scenarios

### S0 — Nominal operation

The complete topology operates without injected failures. This scenario provides baseline measurements for RTT, packet loss and TCP throughput.

### S1 — Failure of link l1-s1

The link between leaf switch `l1` and spine switch `s1` is disabled. The simulator starts ICMP probes after the cut and records the interval until the first successful response.

### S2 — Failure of link l2-s2

The link between leaf switch `l2` and spine switch `s2` is disabled and the same post-cut probe is applied. The active forwarding path at the instant of the cut is unknown in the historical CSVs.

## Measured metrics

- Median round-trip time: RTT p50.
- 95th percentile round-trip time: RTT p95.
- ICMP packet loss percentage in nominal operation or before the cut.
- TCP throughput using `iperf3` in nominal operation or after the post-cut probe.
- Interval from the start of post-cut ICMP probing to the first response.

## Requirements

- Ubuntu 20.04 or a compatible Debian-based distribution.
- Python 3.8 or later.
- Mininet.
- Open vSwitch.
- iperf3.
- NumPy.
- pandas.
- Matplotlib.

## Installation

Clone the repository and enter the project directory:

```bash
git clone https://github.com/carloskoo1/Hybrid-DataCenter-LeafSpine-Simulator.git
cd Hybrid-DataCenter-LeafSpine-Simulator
```

Verify and install the dependencies:

```bash
chmod +x scripts/*.sh scripts/*.py
./scripts/ensure_deps.sh
```

Python dependencies can also be installed with:

```bash
python3 -m pip install --user -r requirements.txt
```

## Running the complete experiment

Execute all three scenarios on a dedicated lab VM. The runner's cleanup can remove other Mininet and Open vSwitch resources on that VM. Use a fresh output directory to keep the archived CSVs intact:

```bash
RUN_ROOT="$(mktemp -d)" ./scripts/run_all.sh
```

Default parameters:

```text
MODE=stp
DUR=30
PAR=4
LOSS_LS=0.2
```

A custom execution can be performed as follows:

```bash
RUN_ROOT="$(mktemp -d)" DUR=20 PAR=2 MODE=stp LOSS_LS=0.2 ./scripts/run_all.sh
```

## Running the simulator directly

From the repository root on the same dedicated VM, execute all scenarios in a new working directory:

```bash
repo="$PWD"
cd "$(mktemp -d)"
sudo python3 "$repo/scripts/dc_sim_fase2.py" \
    --mode stp \
    --all \
    --dur 30 \
    --par 4 \
    --loss-ls 0.2
```

Display the available parameters from the repository root:

```bash
python3 scripts/dc_sim_fase2.py --help
```

## Output files

Generated files are stored under `$RUN_ROOT/results/` when running the wrapper. The tracked `results/` directory contains the historical evidence:

```text
results/
├── S0.csv
├── S1.csv
├── S2.csv
├── tabla_bench_fase2.csv
├── Fig_B1_rtt_p50.png
├── Fig_B1_rtt_p95.png
├── Fig_B1_perdida.png
├── Fig_B2_failover.png
├── Fig_B2_throughput.png
└── logs/
```

## Example results

The following values are the fourth data row of each archived CSV, also recorded in `tabla_bench_fase2.csv`. The thesis presents all four rows and separately identifies the third data row. The archive does not establish a common run ID across scenarios.

| Scenario | RTT p50 (ms) | RTT p95 (ms) | Pre-cut or nominal ICMP loss (%) | Throughput (Mbps) | First post-cut ICMP (s) |
|---|---:|---:|---:|---:|---:|
| S0 | 12.60 | 13.00 | 0.00 | 263.37 | N/A |
| S1 | 12.80 | 13.60 | 5.00 | 289.46 | 12.56 |
| S2 | 12.80 | 13.10 | 0.00 | 143.35 | 0.014 |

Measurements can vary between executions because of CPU scheduling, virtual-interface processing, TCP dynamics and the state of the host operating system.

For scientific analysis, each scenario should be repeated under equivalent conditions and reported using descriptive statistics and confidence intervals.

## Regenerating figures

The legacy plotting utility selects the first row of each CSV. Run it in a separate checkout because it writes to that checkout's `results/` directory. For the numerical tables in V30, use `scripts/reproducir_v30.py`.

```bash
python3 scripts/fase2_make_all.py
```

## Cleaning Mininet and Open vSwitch

If a simulation is interrupted in a dedicated lab VM, execute:

```bash
./scripts/cleanup.sh
```

## Project structure

```text
Hybrid-DataCenter-LeafSpine-Simulator/
├── .gitignore
├── README.md
├── SYSTEM_REQUIREMENTS.md
├── requirements.txt
├── results/
└── scripts/
    ├── cleanup.sh
    ├── dc_sim_fase2.py
    ├── ensure_deps.sh
    ├── fase2_make_all.py
    └── run_all.sh
```

## Reproducibility considerations

Special attention should be given to:

- Repeating every scenario under equivalent host conditions.
- Recording the operating-system and software versions.
- Avoiding unrelated CPU-intensive processes during measurements.
- Using the same number of parallel TCP streams.
- Maintaining identical STP timers and bridge priorities.
- Verifying whether a failed link belonged to the active STP forwarding path.

## Version

- Simulator version: 4.2
- Initial development year: 2025
- Repository organization and reproducibility update: 2026


## Materiales de la tesis V43

[Anexos 2–5: formatos, consolidados y verificadores](reproducibilidad/v39/README.md). Incluye formatos reconstruidos identificados como tales, fuentes de las transcripciones y verificación SHA-256. La carpeta histórica `v39` conserva su ruta. El [caso hospitalario vigente para V43](reproducibilidad/v39/caso_hospital/CASO_HOSPITAL_REPLICA.zip) se reproduce extrayendo el ZIP y ejecutando `python replicar.py`. Los materiales V30 y resultados históricos se conservan.
