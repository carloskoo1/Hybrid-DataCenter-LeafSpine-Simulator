# System Requirements

## Recommended environment

The simulator was developed for Linux-based environments with support for network namespaces, virtual Ethernet interfaces and Open vSwitch.

Recommended configuration:

- Ubuntu 20.04 LTS or later.
- Python 3.8 or later.
- Linux kernel with network namespace support.
- Administrative privileges through `sudo`.
- At least 4 GB of RAM.
- At least two available CPU cores.

## Operating-system dependencies

Install the required system packages with:

```bash
sudo apt-get update

sudo apt-get install -y \
    mininet \
    openvswitch-switch \
    iperf3 \
    python3 \
    python3-pip
```

## Verify installed components

```bash
mn --version
ovs-vsctl --version
iperf3 --version
python3 --version
```

## Python dependencies

Install the Python modules declared in `requirements.txt`:

```bash
python3 -m pip install --user -r requirements.txt
```

The project requires:

- NumPy
- pandas
- Matplotlib

Mininet should preferably be installed through the operating-system package manager instead of pip.

## Open vSwitch service

Verify that the Open vSwitch service is running:

```bash
sudo systemctl status openvswitch-switch
```

Restart the service when required:

```bash
sudo systemctl restart openvswitch-switch
```

## Execution permissions

The simulation creates network namespaces, virtual Ethernet interfaces and Open vSwitch bridges. Consequently, execution requires administrative privileges.

The complete experiment can be launched with:

```bash
./scripts/run_all.sh
```

The script invokes the Mininet simulator using `sudo`.

## Environment cleanup

Before or after an interrupted experiment, remove stale Mininet and Open vSwitch resources with:

```bash
./scripts/cleanup.sh
```

The cleanup script performs:

- Mininet cleanup.
- Removal of Open vSwitch bridges.
- Removal of residual virtual Ethernet interfaces.
- Removal of residual network namespaces.
- Restart of the Open vSwitch service.
- Termination of stale iperf3 processes.

## Dependency verification script

The repository includes an automated dependency checker:

```bash
./scripts/ensure_deps.sh
```

This script checks the operating-system packages and installs the required Python modules.
