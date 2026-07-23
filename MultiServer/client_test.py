"""
client_test.py

Connects to two (or more) of the servers started by multi_server.py and
proves that their datastores are fully independent:

1. Read holding registers from server A and server B -- their default
   values should differ (multi_server.py seeds each server differently).
2. Write a unique "marker" value + flip a coil on server A only.
3. Read both servers again and confirm:
     - server A now shows the marker/coil we just wrote.
     - server B is completely unaffected.

Run:
    # terminal 1
    python multi_server.py --ports 5020 5021
    python client_test.py --ports 5020 5021

Exits with status 0 and prints "PASS" on success, status 1 and "FAIL"
otherwise.
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from pymodbus.client import AsyncModbusTcpClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("client_test")

MARKER_VALUE = 9999


async def read_holding(client: AsyncModbusTcpClient, unit_id: int, count: int) -> list[int]:
    result = await client.read_holding_registers(address=0, count=count, slave=unit_id)
    if result.isError():
        raise RuntimeError(f"read_holding_registers failed: {result}")
    return list(result.registers)


async def read_coil(client: AsyncModbusTcpClient, unit_id: int) -> bool:
    result = await client.read_coils(address=0, count=1, slave=unit_id)
    if result.isError():
        raise RuntimeError(f"read_coils failed: {result}")
    return bool(result.bits[0])


async def run(host: str, port_a: int, port_b: int, unit_id: int, register_count: int) -> bool:
    async with (
        AsyncModbusTcpClient(host, port=port_a) as client_a,
        AsyncModbusTcpClient(host, port=port_b) as client_b,
    ):
        if not client_a.connected:
            raise RuntimeError(f"could not connect to server A on {host}:{port_a}")
        if not client_b.connected:
            raise RuntimeError(f"could not connect to server B on {host}:{port_b}")

        initial_a = await read_holding(client_a, unit_id, register_count)
        initial_b = await read_holding(client_b, unit_id, register_count)
        log.info("Server A (port %d) initial holding registers: %s", port_a, initial_a)
        log.info("Server B (port %d) initial holding registers: %s", port_b, initial_b)

        if initial_a == initial_b:
            log.warning(
                "Server A and B report identical initial values -- "
                "check that multi_server.py is seeding distinct defaults."
            )

        log.info("Writing marker value %d to server A holding register 0 only", MARKER_VALUE)
        write_result = await client_a.write_register(address=0, value=MARKER_VALUE, slave=unit_id)
        if write_result.isError():
            raise RuntimeError(f"write_register on server A failed: {write_result}")

        log.info("Writing coil 0 = True on server A only")
        coil_result = await client_a.write_coil(address=0, value=True, slave=unit_id)
        if coil_result.isError():
            raise RuntimeError(f"write_coil on server A failed: {coil_result}")

        await asyncio.sleep(0.2)  # let the writes settle

        after_a = await read_holding(client_a, unit_id, register_count)
        after_b = await read_holding(client_b, unit_id, register_count)
        coil_a = await read_coil(client_a, unit_id)
        coil_b = await read_coil(client_b, unit_id)

    log.info("Server A holding[0] after write = %d (expected %d)", after_a[0], MARKER_VALUE)
    log.info("Server B holding[0] after write = %d (expected unchanged: %d)", after_b[0], initial_b[0])
    log.info("Server A coil[0] after write = %s (expected True)", coil_a)
    log.info("Server B coil[0] after write = %s (expected unchanged: False)", coil_b)

    ok = True
    if after_a[0] != MARKER_VALUE:
        log.error("FAIL: server A did not accept the register write")
        ok = False
    if after_b[0] != initial_b[0]:
        log.error("FAIL: server B's holding register 0 changed -- servers are NOT isolated!")
        ok = False
    if coil_a is not True:
        log.error("FAIL: server A coil write did not take effect")
        ok = False
    if coil_b is not False:
        log.error("FAIL: server B coil changed -- servers are NOT isolated!")
        ok = False

    return ok


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Verify datastore isolation between two multi_server.py instances.")
    parser.add_argument("--host", default="127.0.0.1", help="host the servers are bound to (default: 127.0.0.1)")
    parser.add_argument(
        "--ports",
        type=int,
        nargs="+",
        default=[5020, 5021],
        help="at least two ports to test; only the first two are used (default: 5020 5021)",
    )
    parser.add_argument("--unit-id", type=int, default=1, help="Modbus unit/slave id to use (default: 1)")
    parser.add_argument("--register-count", type=int, default=10, help="registers to read per check (default: 10)")
    return parser


def main() -> None:
    args = build_arg_parser().parse_args()
    if len(args.ports) < 2:
        raise SystemExit("Need at least two ports to test isolation, e.g. --ports 5020 5021")

    port_a, port_b = args.ports[0], args.ports[1]
    ok = asyncio.run(run(args.host, port_a, port_b, args.unit_id, args.register_count))

    if ok:
        log.info("PASS: servers on port %d and %d maintain independent, isolated datastores.", port_a, port_b)
    else:
        log.error("FAIL: isolation check failed -- see errors above.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
