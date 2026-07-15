#!/usr/bin/env bash
set -euo pipefail

echo "[CLEAN] mn -c"
sudo mn -c || true

echo "[CLEAN] del OVS bridges"
for br in $(sudo ovs-vsctl list-br); do
  sudo ovs-vsctl --if-exists del-br "$br"
done

echo "[CLEAN] del veth"
for i in $(ip -o link show type veth | cut -d: -f2 | tr -d ' '); do
  sudo ip link del "$i" 2>/dev/null || true
done

echo "[CLEAN] del netns"
for ns in $(ip netns list 2>/dev/null | awk '{print $1}'); do
  sudo ip netns del "$ns" 2>/dev/null || true
done

echo "[CLEAN] restart OVS"
sudo systemctl restart openvswitch-switch || true

echo "[CLEAN] kill iperf3/iperf"
sudo pkill -9 iperf3 iperf 2>/dev/null || true

echo "[CLEAN] listo."
