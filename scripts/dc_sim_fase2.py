#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dc_sim_fase2.py  (v4.2)
Topología Leaf-Spine (4 switches, 4 hosts) con mediciones de RTT/Throughput y eventos de failover.
- Modo STP: L2 autónomo, actions=NORMAL, STP habilitado y timers ajustados.
- Modo NORMAL: L2 autónomo, actions=NORMAL, sin STP.
- Warm-up: ARP/ping para estabilizar antes de medir.
- Iperf3: parser híbrido (JSON y texto).
- HTB tuning opcional para evitar warnings de 'quantum ... big (r2q)'.
- Generación automática de gráficos y tabla consolidada al final.

Requisitos:
- Mininet >= 2.3.1
- OVS (2.13+ recomendado)
- iperf3 instalado en el host
- matplotlib para gráficos: sudo apt-get install -y python3-matplotlib

Autor: JK para Carlos (2025-10-28)
"""

import os
import re
import csv
import json
import time
import math
import argparse
import subprocess
from pathlib import Path
from statistics import median

# Backend no interactivo para servidores/headless
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from mininet.net import Mininet
from mininet.node import OVSBridge, OVSSwitch
from mininet.link import TCLink
from mininet.topo import Topo
from mininet.log import setLogLevel


# ---------------------- Utilitarios shell ---------------------- #

def sh(cmd: str) -> str:
    """Ejecuta bash como root y retorna stdout+stderr."""
    return subprocess.getoutput(f"sudo bash -lc '{cmd}'")

def sleep_s(seconds: float):
    time.sleep(seconds)


# ---------------------- Topología ---------------------- #

class LeafSpineTopo(Topo):
    """
    2 SPINE (s1,s2) - 2 LEAF (l1,l2)
    Hosts:
      h1,h2 -> l1
      h3,h4 -> l2
    Enlaces:
      host<->leaf: 1ms, sin pérdida
      leaf<->spine: 2ms, pérdida configurable (loss_ls)
    """
    def build(self, loss_ls: float = 0.0):
        # Switches
        s1 = self.addSwitch('s1')  # spine
        s2 = self.addSwitch('s2')  # spine
        l1 = self.addSwitch('l1')  # leaf
        l2 = self.addSwitch('l2')  # leaf

        # Hosts
        h1 = self.addHost('h1', ip='10.0.0.1/24')
        h2 = self.addHost('h2', ip='10.0.0.2/24')
        h3 = self.addHost('h3', ip='10.0.0.3/24')
        h4 = self.addHost('h4', ip='10.0.0.4/24')

        # Host <-> Leaf
        for h in ('h1', 'h2'):
            self.addLink(h, 'l1', cls=TCLink, delay='1ms', loss=0)
        for h in ('h3', 'h4'):
            self.addLink(h, 'l2', cls=TCLink, delay='1ms', loss=0)

        # Leaf <-> Spine (pérdida configurable)
        self.addLink('l1', 's1', cls=TCLink, delay='2ms', loss=loss_ls)
        self.addLink('l1', 's2', cls=TCLink, delay='2ms', loss=loss_ls)
        self.addLink('l2', 's1', cls=TCLink, delay='2ms', loss=loss_ls)
        self.addLink('l2', 's2', cls=TCLink, delay='2ms', loss=loss_ls)


def build_net(loss_ls: float = 0.0, switch_cls=OVSSwitch) -> tuple:
    """Crea Mininet con la topo leaf-spine y retorna (net, (s1,s2,l1,l2), (h1,h2,h3,h4))."""
    topo = LeafSpineTopo(loss_ls=loss_ls)
    net = Mininet(topo=topo, link=TCLink, controller=None, waitConnected=False,
                  switch=switch_cls, autoStaticArp=False)
    s1, s2, l1, l2 = net.get('s1', 's2', 'l1', 'l2')
    h1, h2, h3, h4 = net.get('h1', 'h2', 'h3', 'h4')
    return net, (s1, s2, l1, l2), (h1, h2, h3, h4)


# ---------------------- L2 autónomo + STP/NORMAL ---------------------- #

def prep_bridges(bridges, use_stp: bool, stp_hello=2, stp_max_age=6, stp_fwd_delay=4,
                 stp_priorities=None):
    """
    Fuerza modo L2 autónomo:
      - sin controlador
      - fail_mode=standalone
      - flow por defecto NORMAL
      - STP ON (opcional) + timers + prioridades
    """
    names = [b.name if hasattr(b, 'name') else str(b) for b in bridges]
    # Desacoplar de cualquier controlador y modo standalone
    for br in names:
        sh(f"ovs-vsctl --if-exists del-controller {br}")
        sh(f"ovs-vsctl set-fail-mode {br} standalone")
        # flow por defecto NORMAL (tabla 0)
        sh(f"ovs-ofctl del-flows {br} || true")
        sh(f"ovs-ofctl add-flow {br} 'priority=0,actions=NORMAL'")

    # STP
    if use_stp:
        for br in names:
            sh(f"ovs-vsctl set Bridge {br} stp_enable=true")
        # Timers
        for br in names:
            sh(f"ovs-vsctl set Bridge {br} other_config:stp-hello-time={int(stp_hello)}")
            sh(f"ovs-vsctl set Bridge {br} other_config:stp-max-age={int(stp_max_age)}")
            sh(f"ovs-vsctl set Bridge {br} other_config:stp-forward-delay={int(stp_fwd_delay)}")
        # Prioridades (menor = root preferido)
        if stp_priorities:
            for br, val in stp_priorities.items():
                sh(f"ovs-vsctl set Bridge {br} other_config:stp-priority={val}")
    else:
        for br in names:
            sh(f"ovs-vsctl set Bridge {br} stp_enable=false")

    return names


def tune_htb(net, r2q: int = None, quantum: int = None):
    """
    Ajusta HTB para reducir warnings de 'quantum ... big' y suavizar colas.
    - Si se pasa r2q, cambia el root qdisc (handle 5:) a ese r2q.
    - Si se pasa quantum, cambia la clase 5:1 a ese quantum (bytes).
    Puedes usar uno o ambos parámetros.
    """
    if r2q is None and quantum is None:
        return
    for n in net.hosts + net.switches:
        for intf in n.intfList():
            dev = intf.name
            q = sh(f"tc qdisc show dev {dev}")
            if "htb 5:" in q or "htb 0x5:" in q:
                if r2q is not None:
                    sh(f"tc qdisc change dev {dev} root handle 5: htb default 1 r2q {int(r2q)}")
                if quantum is not None:
                    # NOTA: Mininet suele usar la clase 5:1 para el rate/ceil principal
                    sh(f"tc class change dev {dev} parent 5: classid 5:1 htb rate 1000mbit quantum {int(quantum)}")


# ---------------------- Medición: ping / iperf3 ---------------------- #

def run_ping(h_src, ip_dst: str, count=20, interval=0.2, timeout=1.0) -> dict:
    """Ejecuta ping y retorna dict con p50, p95 y pérdida."""
    out = h_src.cmd(f"ping -c {count} -i {interval} -W {int(timeout)} {ip_dst} 2>&1 || true")
    return parse_ping(out)

def parse_ping(out: str) -> dict:
    """Parses ping output -> métricas."""
    lines = out.strip().splitlines()
    rtts = []
    for ln in lines:
        m = re.search(r'time[=<]([\d.]+)\s*ms', ln)
        if m:
            try:
                rtts.append(float(m.group(1)))
            except ValueError:
                pass
    loss_pct = math.nan
    for ln in lines[::-1]:
        if 'packet loss' in ln:
            m = re.search(r'(\d+(?:\.\d+)?)% packet loss', ln)
            if m:
                loss_pct = float(m.group(1))
                break
    p50 = median(rtts) if rtts else math.nan
    if rtts:
        rtts_sorted = sorted(rtts)
        idx95 = max(0, int(round(0.95*(len(rtts_sorted)-1))))
        p95 = rtts_sorted[idx95]
    else:
        p95 = math.nan
    return {'p50_ms': p50, 'p95_ms': p95, 'loss_pct': loss_pct}

def run_iperf3(h_client, h_server, dur=10, par=2) -> float:
    """
    Ejecuta iperf3 cliente->servidor y retorna throughput en Mbps.
    Parser híbrido (JSON y texto).
    """
    # Arranque server
    h_server.cmd("pkill -9 iperf3 || true")
    srv = h_server.popen("iperf3 -s --one-off --forceflush", shell=True)
    sleep_s(0.5)
    out = h_client.cmd(f"iperf3 -c {h_server.IP()} -P {par} -t {dur} -J --forceflush 2>&1 || true")
    try:
        tput = parse_iperf3(out)
    finally:
        srv.terminate()
        srv.wait(timeout=3)
    return tput

def parse_iperf3(out: str) -> float:
    """
    Parser híbrido:
    1) Intentar JSON (sum_received/sum_sent bits_per_second)
    2) Fallback: texto con 'Mbits/sec'
    """
    try:
        j = json.loads(out)
        end = j.get("end", {})
        sums = end.get("sum_received") or end.get("sum_sent") or {}
        bps = sums.get("bits_per_second")
        if bps:
            return float(bps) / 1e6
        if "streams" in end:
            total = 0.0
            for s in end["streams"]:
                b = s.get("receiver", {}).get("bits_per_second") or s.get("sender", {}).get("bits_per_second") or 0.0
                total += float(b)
            if total > 0:
                return total / 1e6
    except Exception:
        pass
    rate = math.nan
    lines = out.splitlines()
    for ln in lines[::-1]:
        if ('SUM' in ln or 'receiver' in ln) and 'Mbits/sec' in ln:
            m = re.search(r'([\d.]+)\s*Mbits/sec', ln)
            if m:
                rate = float(m.group(1))
                break
    if math.isnan(rate):
        for ln in lines[::-1]:
            m = re.search(r'\s([\d.]+)\s*Mbits/sec', ln)
            if m:
                rate = float(m.group(1))
                break
    return rate


# ---------------------- Escenarios ---------------------- #

def warmup(h1, h3):
    """Warm-up ARP/ICMP para estabilizar (evita picos iniciales)."""
    h1.cmd("arp -n >/dev/null 2>&1 || true")
    h3.cmd("arp -n >/dev/null 2>&1 || true")
    h1.cmd(f"ping -c 3 -i 0.2 -W 1 {h3.IP()} >/dev/null 2>&1 || true")
    h3.cmd(f"ping -c 3 -i 0.2 -W 1 {h1.IP()} >/dev/null 2>&1 || true")

def scenario_S0(net, h1, h3, dur, par) -> dict:
    """Baseline sin fallas."""
    warmup(h1, h3)
    ping_res = run_ping(h1, h3.IP(), count=20, interval=0.2, timeout=1.0)
    tput = run_iperf3(h1, h3, dur=dur, par=par)
    return {'scenario': 'S0', 'p50_ms': ping_res['p50_ms'], 'p95_ms': ping_res['p95_ms'],
            'loss_pct': ping_res['loss_pct'], 'tput_mbps': tput, 't_failover_s': None}

def _wait_recovery(h_src, ip_dst, max_wait=30.0, interval=0.2) -> float:
    """Pings 1 pkt hasta que responde tras un corte. Retorna segundos o NaN."""
    t0 = time.time()
    deadline = t0 + max_wait
    while time.time() < deadline:
        out = h_src.cmd(f"ping -c 1 -i {interval} -W 1 {ip_dst} 2>&1 || true")
        if "1 received" in out or "1 packets received" in out:
            return time.time() - t0
        sleep_s(interval)
    return math.nan

def scenario_S1(net, h1, h3, dur, par) -> dict:
    """Corte l1<->s1 y medir failover."""
    warmup(h1, h3)
    ping_res = run_ping(h1, h3.IP(), count=20, interval=0.2, timeout=1.0)
    net.configLinkStatus('l1', 's1', 'down')
    t_fail = _wait_recovery(h1, h3.IP(), max_wait=60.0, interval=0.25)
    tput = run_iperf3(h1, h3, dur=dur, par=par)
    return {'scenario': 'S1', 'p50_ms': ping_res['p50_ms'], 'p95_ms': ping_res['p95_ms'],
            'loss_pct': ping_res['loss_pct'], 'tput_mbps': tput,
            't_failover_s': t_fail if not math.isnan(t_fail) else None}

def scenario_S2(net, h1, h3, dur, par) -> dict:
    """Corte l2<->s2 y medir failover."""
    warmup(h1, h3)
    ping_res = run_ping(h1, h3.IP(), count=20, interval=0.2, timeout=1.0)
    net.configLinkStatus('l2', 's2', 'down')
    t_fail = _wait_recovery(h1, h3.IP(), max_wait=60.0, interval=0.25)
    tput = run_iperf3(h1, h3, dur=dur, par=par)
    return {'scenario': 'S2', 'p50_ms': ping_res['p50_ms'], 'p95_ms': ping_res['p95_ms'],
            'loss_pct': ping_res['loss_pct'], 'tput_mbps': tput,
            't_failover_s': t_fail if not math.isnan(t_fail) else None}


# ---------------------- CSV / Gráficos ---------------------- #

CSV_FIELDS = ['scenario', 'p50_ms', 'p95_ms', 'loss_pct', 'tput_mbps', 't_failover_s']

def write_csv_row(path: Path, row: dict):
    newfile = not path.exists()
    with path.open('a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if newfile:
            w.writeheader()
        w.writerow({k: row.get(k, None) for k in CSV_FIELDS})

def save_table_summary(outdir: Path, rows: list):
    """Escribe tabla_bench_fase2.csv con S0/S1/S2."""
    path = outdir / "tabla_bench_fase2.csv"
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, None) for k in CSV_FIELDS})

def _series(xs, ys):
    """Filtra pares válidos (no-NaN)."""
    xs2, ys2 = [], []
    for x, y in zip(xs, ys):
        if y is None:
            continue
        try:
            fy = float(y)
            if math.isnan(fy):
                continue
            xs2.append(x); ys2.append(fy)
        except Exception:
            continue
    return xs2, ys2

def plot_metric(outdir: Path, scenarios: list, values: list, ylabel: str, filename: str):
    xs, ys = _series(scenarios, values)
    if not ys:
        print(f"[WARN] Todas las series de {filename} son NaN. No se genera {filename}")
        return
    plt.figure()
    plt.plot(xs, ys, marker='o')
    plt.xlabel("Escenario")
    plt.ylabel(ylabel)
    plt.grid(True, linestyle='--', alpha=0.5)
    plt.tight_layout()
    path = outdir / filename
    plt.savefig(path, dpi=160)
    plt.close()
    print(f"Generado: {path.name}")

def generate_figures(outdir: Path, rows: list):
    scenarios = [r.get('scenario') for r in rows]
    p50 = [r.get('p50_ms') for r in rows]
    p95 = [r.get('p95_ms') for r in rows]
    loss = [r.get('loss_pct') for r in rows]
    tput = [r.get('tput_mbps') for r in rows]
    fail = [r.get('t_failover_s') for r in rows]

    # Bloque B1: RTT y pérdida
    plot_metric(outdir, scenarios, p50, "RTT p50 (ms)", "Fig_B1_rtt_p50.png")
    plot_metric(outdir, scenarios, p95, "RTT p95 (ms)", "Fig_B1_rtt_p95.png")
    plot_metric(outdir, scenarios, loss, "Pérdida de paquetes (%)", "Fig_B1_perdida.png")

    # Bloque B2: failover y throughput
    plot_metric(outdir, scenarios, fail, "Tiempo de failover (s)", "Fig_B2_failover.png")
    plot_metric(outdir, scenarios, tput, "Throughput (Mbps)", "Fig_B2_throughput.png")


# ---------------------- Orquestación ---------------------- #

def run_all(mode: str, dur: int, par: int, loss_ls: float,
            use_htb_tuning: bool, r2q: int, quantum: int,
            stp: bool, stp_hello: int, stp_max_age: int, stp_fwd_delay: int,
            stp_priorities: dict):
    """
    Ejecuta S0, S1, S2 en un único arranque de topología por escenario (aislado),
    y genera CSVs + tabla consolidada + figuras.
    """
    outdir = Path("results")
    outdir.mkdir(parents=True, exist_ok=True)

    scenarios = [('S0', scenario_S0), ('S1', scenario_S1), ('S2', scenario_S2)]
    rows = []
    for name, fn in scenarios:
        net, (s1, s2, l1, l2), (h1, h2, h3, h4) = build_net(loss_ls=loss_ls, switch_cls=OVSSwitch)
        net.start()
        try:
            prep_bridges([s1, s2, l1, l2],
                         use_stp=stp,
                         stp_hello=stp_hello,
                         stp_max_age=stp_max_age,
                         stp_fwd_delay=stp_fwd_delay,
                         stp_priorities=stp_priorities)

            if stp:
                sleep_s(12.0)

            if use_htb_tuning and (r2q or quantum):
                tune_htb(net, r2q=r2q, quantum=quantum)

            res = fn(net, h1, h3, dur, par)
            print(f"=== Resumen [{name}] ===")
            print(json.dumps(res, indent=2))
            write_csv_row(outdir / f"{name}.csv", res)
            print(f"*** CSV escrito: {outdir / (name + '.csv')}")
            rows.append(res)
        finally:
            net.stop()
            sh("mn -c >/dev/null 2>&1 || true")

    # Tabla y figuras
    save_table_summary(outdir, rows)
    generate_figures(outdir, rows)


# ---------------------- Main ---------------------- #

def main():
    parser = argparse.ArgumentParser(description="Simulación Leaf-Spine Fase 2 (RTT/Throughput/Failover)")
    parser.add_argument('--mode', choices=['stp', 'normal'], default='stp',
                        help='Modo de operación L2 (stp: STP ON; normal: sin STP).')
    parser.add_argument('--all', action='store_true', help='Ejecutar S0, S1 y S2.')
    parser.add_argument('--dur', type=int, default=12, help='Duración iperf3 por escenario (s).')
    parser.add_argument('--par', type=int, default=2, help='Número de flujos paralelos iperf3.')
    parser.add_argument('--loss-ls', type=float, default=0.2, help='Pérdida (%%) en enlaces leaf<->spine.')
    parser.add_argument('--r2q', type=int, default=None, help='HTB r2q (opcional).')
    parser.add_argument('--quantum', type=int, default=None, help='HTB quantum en bytes (opcional).')
    parser.add_argument('--no-htb-tuning', action='store_true', help='No aplicar ajuste HTB.')
    # Timers STP
    parser.add_argument('--stp-hello', type=int, default=2, help='STP hello time (s).')
    parser.add_argument('--stp-max-age', type=int, default=6, help='STP max age (s).')
    parser.add_argument('--stp-forward-delay', type=int, default=4, help='STP forward delay (s).')
    # Prioridades STP (menor = más preferido)
    parser.add_argument('--stp-prio-s1', type=lambda x:int(x,0), default=0x0000, help='STP priority s1 (hex o dec).')
    parser.add_argument('--stp-prio-s2', type=lambda x:int(x,0), default=0x2000, help='STP priority s2 (hex o dec).')
    parser.add_argument('--stp-prio-l1', type=lambda x:int(x,0), default=0x8000, help='STP priority l1 (hex o dec).')
    parser.add_argument('--stp-prio-l2', type=lambda x:int(x,0), default=0x8000, help='STP priority l2 (hex o dec).')

    args = parser.parse_args()
    setLogLevel('warning')

    stp = (args.mode == 'stp')
    stp_priorities = {'s1': args.stp_prio_s1, 's2': args.stp_prio_s2,
                      'l1': args.stp_prio_l1, 'l2': args.stp_prio_l2}
    use_htb_tuning = not args.no_htb_tuning

    if args.all:
        run_all(mode=args.mode,
                dur=args.dur,
                par=args.par,
                loss_ls=args.loss_ls,
                use_htb_tuning=use_htb_tuning,
                r2q=args.r2q,
                quantum=args.quantum,
                stp=stp,
                stp_hello=args.stp_hello,
                stp_max_age=args.stp_max_age,
                stp_fwd_delay=args.stp_forward_delay,
                stp_priorities=stp_priorities)
    else:
        # Ejecución rápida solo S0 (y genera tabla/figs con un único punto)
        outdir = Path("results")
        outdir.mkdir(parents=True, exist_ok=True)

        net, (s1, s2, l1, l2), (h1, h2, h3, h4) = build_net(loss_ls=args.loss_ls, switch_cls=OVSSwitch)
        net.start()
        try:
            prep_bridges([s1, s2, l1, l2],
                         use_stp=stp,
                         stp_hello=args.stp_hello,
                         stp_max_age=args.stp_max_age,
                         stp_fwd_delay=args.stp_forward_delay,
                         stp_priorities=stp_priorities)
            if stp:
                sleep_s(12.0)
            if use_htb_tuning and (args.r2q or args.quantum):
                tune_htb(net, r2q=args.r2q, quantum=args.quantum)

            res = scenario_S0(net, h1, h3, dur=args.dur, par=args.par)
            print(json.dumps(res, indent=2))
            write_csv_row(outdir / "S0.csv", res)
            save_table_summary(outdir, [res])
            generate_figures(outdir, [res])
        finally:
            net.stop()
            sh("mn -c >/dev/null 2>&1 || true")


if __name__ == '__main__':
    main()
