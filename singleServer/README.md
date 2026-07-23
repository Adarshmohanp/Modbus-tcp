# Modbus TCP Relay Simulator

A small practice project that simulates a protection relay speaking Modbus
TCP, plus a client that polls and controls it. It's meant to mirror the
workflow you'd use against a real protection relay: one side acts as the
Modbus **server (slave)**, the other as the **client (master)**.

## Files

- `relay_simulator.py` — the **server**. Exposes a simulated protection
  relay over Modbus TCP: live current/voltage readings, breaker
  open/closed status, and configurable protection settings. A background
  thread makes the simulation feel alive by fluctuating measurements,
  responding to breaker commands, and auto-tripping on overcurrent.
- `relay_client.py` — the **client**. Polls the simulator like a SCADA
  system would, then demonstrates writing settings and sending breaker
  commands.

## Requirements

- Python 3.8+
- [`pymodbus`](https://pypi.org/project/pymodbus/)

```bash
pip install pymodbus
```

## Usage

1. Start the simulated relay server in one terminal:

   ```bash
   python relay_simulator.py
   ```

2. In a second terminal, run the client:

   ```bash
   python relay_client.py
   ```

The client connects to `127.0.0.1:5020`, polls the relay's status, then
walks through a demo sequence: lowering the overcurrent pickup setting,
closing the breaker, tripping the breaker, and finally restoring normal
settings.

## Register Map

This is a made-up map for practice purposes — a real relay would ship
with its own map in its manual.

### Coils (0xxxx) — read/write bits, control commands

| Address | Description |
|---------|-------------|
| 0 | Breaker close command (write 1 to close breaker) |
| 1 | Breaker trip command (write 1 to trip/open breaker) |

### Discrete Inputs (1xxxx) — read-only bits, status

| Address | Description |
|---------|-------------|
| 0 | Breaker closed status (1 = closed, 0 = open) |
| 1 | Relay healthy (1 = healthy) |

### Input Registers (3xxxx) — read-only 16-bit, live measurements

| Address | Description |
|---------|-------------|
| 0 | Phase A current (value x10, e.g. 1234 = 123.4 A) |
| 1 | Phase B current (value x10) |
| 2 | Phase C current (value x10) |
| 3 | Bus voltage (value x10, e.g. 4157 = 415.7 V) |

### Holding Registers (4xxxx) — read/write 16-bit, settings

| Address | Description |
|---------|-------------|
| 0 | Overcurrent pickup setting (value x10, e.g. 1500 = 150.0 A) |
| 1 | Trip time delay setting (value x10 seconds, e.g. 50 = 5.0 s) |

## Connection Details

- Host: `127.0.0.1`
- Port: `5020` (standard Modbus TCP port 502 requires root/admin
  privileges, so this uses 5020 instead)
