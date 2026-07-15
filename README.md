# Hybrid Data Center Leaf-Spine Simulator

Scientific simulation environment developed to evaluate the operational performance and resilience of a centralized-hybrid data center network architecture.

The simulator implements a redundant Layer 2 leaf-spine topology using Mininet and Open vSwitch. It measures latency, packet loss, TCP throughput and service recovery after controlled link failures.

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

The link between leaf switch `l1` and spine switch `s1` is disabled. The simulator measures packet loss and service recovery after STP reconvergence.

### S2 — Failure of link l2-s2

The link between leaf switch `l2` and spine switch `s2` is disabled. The simulator measures recovery through the redundant path available in the topology.

## Measured metrics

- Median round-trip time: RTT p50.
- 95th percentile round-trip time: RTT p95.
- Packet loss percentage.
- TCP throughput using `iperf3`.
- Service recovery time after link failure.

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
git clone <REPOSITORY_URL>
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

Execute all three scenarios:

```bash
./scripts/run_all.sh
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
DUR=20 PAR=2 MODE=stp LOSS_LS=0.2 ./scripts/run_all.sh
```

## Running the simulator directly

Execute all scenarios:

```bash
sudo python3 scripts/dc_sim_fase2.py \
    --mode stp \
    --all \
    --dur 30 \
    --par 4 \
    --loss-ls 0.2
```

Display the available parameters:

```bash
python3 scripts/dc_sim_fase2.py --help
```

## Output files

Generated files are stored in `results/`:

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

The following values correspond to one experimental execution:

| Scenario | RTT p50 (ms) | RTT p95 (ms) | Loss (%) | Throughput (Mbps) | Failover (s) |
|---|---:|---:|---:|---:|---:|
| S0 | 12.60 | 13.00 | 0.00 | 263.37 | N/A |
| S1 | 12.80 | 13.60 | 5.00 | 289.46 | 12.56 |
| S2 | 12.80 | 13.10 | 0.00 | 143.35 | 0.014 |

Measurements can vary between executions because of CPU scheduling, virtual-interface processing, TCP dynamics and the state of the host operating system.

For scientific analysis, each scenario should be repeated under equivalent conditions and reported using descriptive statistics and confidence intervals.

## Regenerating figures

The table and figures can be regenerated from existing CSV files without rerunning Mininet:

```bash
python3 scripts/fase2_make_all.py
```

## Cleaning Mininet and Open vSwitch

If a simulation is interrupted, execute:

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
