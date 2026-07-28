"""
Server.py  (older pymodbus 3.x API)

ONE Modbus TCP server (one simulated PLC) that many clients connect to at
the same time. This is the realistic setup: a single device watched and
controlled by several clients at once (e.g. a SCADA screen, a data logger,
an engineer's laptop).

You do NOT need special code to allow multiple clients -- pymodbus's
StartTcpServer already accepts many simultaneous connections. All connected
clients share the SAME register memory, so a value written by one client is
immediately visible to the others.

Run this in one terminal, then run Client.py in another.

API NOTE: this file uses the OLDER pymodbus names:
  - ModbusSlaveContext   (newer 3.14 renamed this to ModbusDeviceContext)
  - slaves=              (newer 3.14 uses devices=)
  - zero_mode=True       (removed in newer 3.14)
  - block start address 0 (newer 3.14 requires 1)
If you get an ImportError on ModbusSlaveContext, your pymodbus is 3.14+
and you'd need the newer names instead.
"""

import logging
from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusSlaveContext,
    ModbusServerContext,
)
from pymodbus.server import StartTcpServer

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("server")

HOST = "127.0.0.1"
PORT = 5020


def build_context():
    # shortcut: every block starts at address 0
    block = lambda vals: ModbusSequentialDataBlock(0, vals)
    slave = ModbusSlaveContext(
        di=block([0] * 100),          # discrete inputs
        co=block([0] * 100),          # coils
        ir=block(list(range(100))),   # input registers (value = its address)
        hr=block([0] * 100),          # holding registers, all start at 0
        zero_mode=True,               # address 0 means index 0
    )
    return ModbusServerContext(slaves=slave, single=True)


def main():
    context = build_context()
    log.info(f"Single server (one PLC) listening on {HOST}:{PORT}")
    log.info("Many clients can connect at once. Ctrl+C to stop.")
    StartTcpServer(context=context, address=(HOST, PORT))


if __name__ == "__main__":
    main()