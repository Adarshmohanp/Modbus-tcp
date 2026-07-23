# Modbus TCP Multi-Server

Runs several independent Modbus TCP server instances at once, each with its
own port and its own isolated datastore (coils, discrete inputs, holding
registers, input registers). Useful for simulating multiple distinct
Modbus devices during development/testing without needing separate hardware.

## Files

- `multi_server.py` — spins up N Modbus TCP servers concurrently with
  asyncio. Each server:
  - binds to its own host:port
  - has its own datastore, seeded with distinct default values
  - runs a background task that periodically perturbs its input registers
    and bumps a holding-register "uptime counter" (simulated live data)
  - shuts down gracefully on Ctrl+C (SIGINT) or SIGTERM
- `client_test.py` — connects to two running servers and proves their
  datastores are isolated: reads both, writes a marker value + coil to one,
  then confirms the other is untouched.

## Requirements

- Python 3.11+ (uses `asyncio.TaskGroup`)
- `pymodbus` 3.x (tested against 3.6.9)

```bash
pip install pymodbus
```

## Running it

**Terminal 1 — start the servers** (defaults to ports 5020, 5021, 5022):

```bash
python multi_server.py
```

Or customize everything via flags:

```bash
python multi_server.py --host 127.0.0.1 --ports 5020 5021 5022 5023 \
    --unit-id 1 --register-count 10 --update-interval 2 --log-level INFO
```

Expected output:

```
2026-07-23 ... [INFO] multi_server: starting 3 Modbus TCP server(s) on ports: [5020, 5021, 5022]
2026-07-23 ... [INFO] multi_server.server:5020: starting on 127.0.0.1:5020 (unit id=1, holding_base=1000, input_base=1500)
2026-07-23 ... [INFO] multi_server.server:5021: starting on 127.0.0.1:5021 (unit id=1, holding_base=2000, input_base=2500)
2026-07-23 ... [INFO] multi_server.server:5022: starting on 127.0.0.1:5022 (unit id=1, holding_base=3000, input_base=3500)
2026-07-23 ... [INFO] pymodbus.logging: Server listening.
```

Press `Ctrl+C` to stop; you should see each server log a graceful shutdown:

```
2026-07-23 ... [INFO] multi_server: received SIGINT, shutting down all servers...
2026-07-23 ... [INFO] multi_server.server:5020: shutdown requested, closing listener
2026-07-23 ... [INFO] pymodbus.logging: Server graceful shutdown.
2026-07-23 ... [INFO] multi_server.server:5020: stopped
2026-07-23 ... [INFO] multi_server: all servers stopped cleanly
```

**Terminal 2 — verify isolation:**

```bash
python client_test.py --ports 5020 5021
```

Expected output:

```
... Server A (port 5020) initial holding registers: [1000, 1001, ..., 1008, 1009]
... Server B (port 5021) initial holding registers: [2000, 2001, ..., 2008, 2009]
... Writing marker value 9999 to server A holding register 0 only
... Writing coil 0 = True on server A only
... Server A holding[0] after write = 9999 (expected 9999)
... Server B holding[0] after write = 2000 (expected unchanged: 2000)
... Server A coil[0] after write = True (expected True)
... Server B coil[0] after write = False (expected unchanged: False)
... PASS: servers on port 5020 and 5021 maintain independent, isolated datastores.
```

`client_test.py` exits with status 0 and logs `PASS` when isolation holds,
or status 1 with `FAIL` details if a server's state leaked into another.

## Notes

- Holding register **0** is intentionally left untouched by the background
  live-data updater (it only touches input registers and the *last*
  holding register, used as an uptime counter), so `client_test.py` can
  write to register 0 and read back a deterministic value.
- On Windows, `SIGTERM` delivery from another process is unreliable by OS
  design; `Ctrl+C` (`SIGINT`) and `Ctrl+Break` (`SIGBREAK`) are the
  dependable ways to trigger graceful shutdown there. On Linux/macOS,
  `kill -TERM <pid>` and `Ctrl+C` both work.
