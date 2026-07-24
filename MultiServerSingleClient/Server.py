import threading
from pymodbus.server import StartTcpServer
from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusSlaveContext,
    ModbusServerContext,
)


def make_context(hr_seed):
    block = lambda vals: ModbusSequentialDataBlock(0, vals)
    slave = ModbusSlaveContext(
        di=block([0] * 100),                          # discrete inputs
        co=block([0] * 100),                          # coils
        ir=block(list(range(100))),                   # input registers
        hr=block([hr_seed + i for i in range(100)]),  # holding registers
    )
    return ModbusServerContext(slaves=slave, single=True)


def run_server(name, host, port, hr_seed):
    context = make_context(hr_seed)
    print(f"[{name}] listening on {host}:{port}")
    StartTcpServer(context=context, address=(host, port))


SERVERS = [
    {"name": "PLC-1", "host": "127.0.0.1", "port": 5020, "hr_seed": 1000},
    {"name": "PLC-2", "host": "127.0.0.1", "port": 5021, "hr_seed": 2000},
    {"name": "PLC-3", "host": "127.0.0.1", "port": 5022, "hr_seed": 3000},
]

if __name__ == "__main__":
    threads = []
    for cfg in SERVERS:
        t = threading.Thread(target=run_server, kwargs=cfg, daemon=True)
        t.start()
        threads.append(t)
    print("All servers running. Ctrl+C to stop.")
    for t in threads:
        t.join()