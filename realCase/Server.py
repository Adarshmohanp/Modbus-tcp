import json
import threading
from pymodbus.server import StartTcpServer
from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusSlaveContext,
    ModbusServerContext,
)


def make_slave_context(slave_id):
    """Give each slave recognizable register values: slave 1 -> 100..109, slave 2 -> 200..209, etc."""
    values = [slave_id * 100 + i for i in range(10)]
    block = ModbusSequentialDataBlock(0, values)
    return ModbusSlaveContext(hr=block, ir=block, co=block, di=block, zero_mode=True)


def run_gateway(gw):
    """Build and start ONE gateway (blocking). Runs inside its own thread."""
    slaves = {s["slave_id"]: make_slave_context(s["slave_id"]) for s in gw["slaves"]}
    context = ModbusServerContext(slaves=slaves, single=False)
    print(f"[GATEWAY UP] {gw['ip']}:{gw['port']}  slaves={sorted(slaves)}")
    StartTcpServer(context=context, address=(gw["ip"], gw["port"]))  # blocks this thread


def main():
    with open("config.json") as f:
        cfg = json.load(f)

    # Validate: no duplicate slave_id within one gateway
    for gw in cfg["gateways"]:
        ids = [s["slave_id"] for s in gw["slaves"]]
        dups = {i for i in ids if ids.count(i) > 1}
        if dups:
            raise ValueError(f"Duplicate slave_id {dups} on {gw['ip']}:{gw['port']}")

    print("Starting simulated gateways... (Ctrl+C to stop)")

    threads = []
    for gw in cfg["gateways"]:
        t = threading.Thread(target=run_gateway, args=(gw,), daemon=True)
        t.start()
        threads.append(t)

    print("All gateways running.\n")

    # Keep the main thread alive so the daemon threads keep running
    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        print("\nServers stopped.")


if __name__ == "__main__":
    main()
