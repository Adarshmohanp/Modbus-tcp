"""
multi_server.py

Runs N independent Modbus TCP server instances concurrently using asyncio.
Each instance has its own datastore (coils, discrete inputs, holding
registers, input registers) and its own TCP port, so state never leaks
between "devices".

Requires Python 3.11+ (uses asyncio.TaskGroup) and pymodbus 3.x (async API).
Tested against pymodbus 3.6.9.

pymodbus version-specific API choices
--------------------------------------
- Servers are built with the `ModbusTcpServer` class directly instead of the
  `StartAsyncTcpServer()` helper. `StartAsyncTcpServer()` just constructs a
  `ModbusTcpServer` internally and calls `serve_forever()` on it without
  handing the object back -- but graceful shutdown needs that object so we
  can call `await server.shutdown()` on each server individually.
- `ModbusTcpServer.serve_forever()` awaits an internal `self.serving` future
  that only resolves once `shutdown()` is called, so "run the server" and
  "stop the server" are just two coroutines racing on that future.
- `ModbusServerContext(slaves={unit_id: ctx, ...}, single=False)` is used
  (instead of `single=True`) so each server can be configured with a
  specific unit/slave id and will reject requests for any other id, just
  like a real multi-drop Modbus setup.
- Live data simulation mutates a running server's registers via
  `slave_context.setValues(function_code, address, values)`, which is the
  supported way to update a datastore from a background task while the
  server is actively serving requests.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import random
import signal
from dataclasses import dataclass

from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusServerContext,
    ModbusSlaveContext,
)
from pymodbus.device import ModbusDeviceIdentification
from pymodbus.server import ModbusTcpServer

# --------------------------------------------------------------------------
# Configuration -- override any of this via command-line flags (see below).
# --------------------------------------------------------------------------

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORTS = [5020, 5021, 5022]
DEFAULT_UNIT_ID = 1
DEFAULT_REGISTER_COUNT = 10  # registers per data block (coils/DI/HR/IR)
DEFAULT_UPDATE_INTERVAL = 2.0  # seconds between simulated live-data updates


@dataclass
class ServerConfig:
    """Everything needed to stand up one independent Modbus TCP server."""

    port: int
    host: str = DEFAULT_HOST
    unit_id: int = DEFAULT_UNIT_ID
    register_count: int = DEFAULT_REGISTER_COUNT
    update_interval: float = DEFAULT_UPDATE_INTERVAL
    holding_base: int = 0  # distinct starting value so servers differ
    input_base: int = 0

    @property
    def name(self) -> str:
        return f"server:{self.port}"


def build_configs(
    host: str,
    ports: list[int],
    unit_id: int,
    register_count: int,
    update_interval: float,
) -> list[ServerConfig]:
    """Create one ServerConfig per port, each seeded with distinct defaults
    so a client reading two servers can immediately tell them apart."""
    configs = []
    for index, port in enumerate(ports):
        base = (index + 1) * 1000  # 1000s for server 0, 2000s for server 1, ...
        configs.append(
            ServerConfig(
                port=port,
                host=host,
                unit_id=unit_id,
                register_count=register_count,
                update_interval=update_interval,
                holding_base=base,
                input_base=base + 500,
            )
        )
    return configs


def build_context(config: ServerConfig) -> tuple[ModbusServerContext, ModbusSlaveContext]:
    """Build a fresh, independent datastore for one server."""
    n = config.register_count
    holding_values = [config.holding_base + i for i in range(n)]
    input_values = [config.input_base + i for i in range(n)]
    coil_values = [0] * n
    discrete_values = [i % 2 for i in range(n)]  # alternating pattern, just to seed something

    slave_context = ModbusSlaveContext(
        di=ModbusSequentialDataBlock(0, discrete_values),
        co=ModbusSequentialDataBlock(0, coil_values),
        hr=ModbusSequentialDataBlock(0, holding_values),
        ir=ModbusSequentialDataBlock(0, input_values),
        zero_mode=True,  # addresses are used as-is, no +1 shift
    )
    # single=False + a {unit_id: context} mapping means this server only
    # answers requests addressed to config.unit_id, like a real device would.
    context = ModbusServerContext(slaves={config.unit_id: slave_context}, single=False)
    return context, slave_context


async def run_updater(
    logger: logging.Logger,
    config: ServerConfig,
    slave_context: ModbusSlaveContext,
    stop_event: asyncio.Event,
) -> None:
    """Background task: periodically perturbs this server's input registers
    (simulated live measurements) and bumps a holding-register uptime
    counter, independently of every other server's data.

    Holding register 0 is deliberately left untouched here so client_test.py
    can write to it and read back a deterministic value -- the counter lives
    in the *last* holding register instead.
    """
    log = logger.getChild("updater")
    counter_address = config.register_count - 1

    while True:
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=config.update_interval)
            return  # stop_event was set -- shut this task down cleanly
        except asyncio.TimeoutError:
            pass  # normal case: interval elapsed, do an update

        current_inputs = slave_context.getValues(4, 0, count=config.register_count)
        noisy = [max(0, v + random.randint(-5, 5)) for v in current_inputs]
        slave_context.setValues(4, 0, noisy)  # function code 4 = input registers

        counter = slave_context.getValues(3, counter_address, count=1)[0]
        slave_context.setValues(3, counter_address, [counter + 1])  # function code 3 = holding

        log.debug("live update -> input=%s holding[%d]=%d", noisy, counter_address, counter + 1)


async def run_one_server(
    config: ServerConfig,
    logger: logging.Logger,
    stop_event: asyncio.Event,
) -> None:
    """Build, start, and (on stop_event) gracefully shut down one server."""
    log = logger.getChild(config.name)
    context, slave_context = build_context(config)

    identity = ModbusDeviceIdentification()
    identity.VendorName = "MultiServerDemo"
    identity.ProductName = f"SimDevice-{config.port}"
    identity.ModelName = "pymodbus-multiserver"
    identity.MajorMinorRevision = "1.0"

    server = ModbusTcpServer(context=context, identity=identity, address=(config.host, config.port))

    log.info(
        "starting on %s:%d (unit id=%d, holding_base=%d, input_base=%d)",
        config.host,
        config.port,
        config.unit_id,
        config.holding_base,
        config.input_base,
    )

    async def watch_for_stop() -> None:
        await stop_event.wait()
        log.info("shutdown requested, closing listener")
        await server.shutdown()

    async with asyncio.TaskGroup() as tg:
        tg.create_task(watch_for_stop(), name=f"{config.name}-stop-watcher")
        tg.create_task(run_updater(log, config, slave_context, stop_event), name=f"{config.name}-updater")
        tg.create_task(server.serve_forever(), name=f"{config.name}-serve")

    log.info("stopped")


async def main_async(configs: list[ServerConfig]) -> None:
    logger = logging.getLogger("multi_server")
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    def request_stop(sig_name: str) -> None:
        if not stop_event.is_set():
            logger.info("received %s, shutting down all servers...", sig_name)
            stop_event.set()

    # SIGTERM may not exist / may not be deliverable the same way on every
    # platform (notably Windows), so we register whatever is available and
    # fall back to the classic signal.signal() API if the event loop doesn't
    # support add_signal_handler() (e.g. Windows' default ProactorEventLoop).
    candidate_signals = [signal.SIGINT]
    if hasattr(signal, "SIGTERM"):
        candidate_signals.append(signal.SIGTERM)
    if hasattr(signal, "SIGBREAK"):  # Windows Ctrl+Break
        candidate_signals.append(signal.SIGBREAK)

    for sig in candidate_signals:
        try:
            loop.add_signal_handler(sig, request_stop, sig.name)
        except NotImplementedError:
            signal.signal(sig, lambda signum, _frame: request_stop(signal.Signals(signum).name))

    logger.info("starting %d Modbus TCP server(s) on ports: %s", len(configs), [c.port for c in configs])

    async with asyncio.TaskGroup() as tg:
        for config in configs:
            tg.create_task(run_one_server(config, logger, stop_event), name=config.name)

    logger.info("all servers stopped cleanly")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run multiple independent Modbus TCP servers.")
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"host/interface to bind (default: {DEFAULT_HOST})")
    parser.add_argument(
        "--ports",
        type=int,
        nargs="+",
        default=DEFAULT_PORTS,
        help=f"one port per server instance (default: {DEFAULT_PORTS})",
    )
    parser.add_argument(
        "--unit-id",
        type=int,
        default=DEFAULT_UNIT_ID,
        help=f"Modbus unit/slave id each server responds to (default: {DEFAULT_UNIT_ID})",
    )
    parser.add_argument(
        "--register-count",
        type=int,
        default=DEFAULT_REGISTER_COUNT,
        help=f"number of registers per data block (default: {DEFAULT_REGISTER_COUNT})",
    )
    parser.add_argument(
        "--update-interval",
        type=float,
        default=DEFAULT_UPDATE_INTERVAL,
        help=f"seconds between simulated live-data updates (default: {DEFAULT_UPDATE_INTERVAL})",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="logging verbosity (default: INFO)",
    )
    return parser


def main() -> None:
    args = build_arg_parser().parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    configs = build_configs(
        host=args.host,
        ports=args.ports,
        unit_id=args.unit_id,
        register_count=args.register_count,
        update_interval=args.update_interval,
    )

    try:
        asyncio.run(main_async(configs))
    except KeyboardInterrupt:
        # Safety net in case Ctrl+C arrives before/outside the signal
        # handlers registered inside main_async().
        pass


if __name__ == "__main__":
    main()
