"""
Client.py  (older pymodbus 3.x API)

Launches THREE independent clients at the same time, all talking to the ONE
server in Server.py. Each client runs in its own thread and does a DIFFERENT
job, so you can watch them share the same device memory:

  - WRITER : every 2 seconds, writes a rising number into holding register 0.
  - READER : every 1 second, reads holding register 0 and prints what it sees.
             (It sees the WRITER's values -- proof that memory is shared.)
  - TOGGLER: every 3 seconds, flips coil 0 ON/OFF and reads it back.

All three connect to the same host:port. This shows one Modbus TCP server
serving many clients concurrently.

Run Server.py first, then run this script.

API NOTE: this file uses the OLDER argument name `slave=` in client calls.
Newer pymodbus 3.14 renamed it to `device_id=`. If you get a TypeError about
an unexpected keyword `slave`, your pymodbus is 3.14+ and you'd need
`device_id=` instead.
"""

import threading
import time
from pymodbus.client import ModbusTcpClient

HOST = "127.0.0.1"
PORT = 5020
UNIT = 1  # device/slave id of the single PLC


def writer():
    """Client #1: keeps writing a rising counter into holding register 0."""
    client = ModbusTcpClient(HOST, port=PORT, timeout=3)
    client.connect()
    value = 100
    for _ in range(5):
        client.write_register(address=0, value=value, slave=UNIT)
        print(f"[WRITER ] wrote {value} to holding register 0")
        value += 100
        time.sleep(2)
    client.close()


def reader():
    """Client #2: keeps reading holding register 0 and prints what it sees.
    It sees whatever the WRITER put there -- shared memory in action."""
    client = ModbusTcpClient(HOST, port=PORT, timeout=3)
    client.connect()
    for _ in range(10):
        rr = client.read_holding_registers(address=0, count=1, slave=UNIT)
        if not rr.isError():
            print(f"[READER ] holding register 0 currently = {rr.registers[0]}")
        time.sleep(1)
    client.close()


def toggler():
    """Client #3: flips coil 0 on and off, and reads it back."""
    client = ModbusTcpClient(HOST, port=PORT, timeout=3)
    client.connect()
    state = True
    for _ in range(3):
        client.write_coil(address=0, value=state, slave=UNIT)
        rc = client.read_coils(address=0, count=1, slave=UNIT)
        seen = rc.bits[0] if not rc.isError() else "?"
        print(f"[TOGGLER] set coil 0 = {state}, read back = {seen}")
        state = not state
        time.sleep(3)
    client.close()


def main():
    print("Starting 3 clients against the single server...\n")
    workers = [
        threading.Thread(target=writer),
        threading.Thread(target=reader),
        threading.Thread(target=toggler),
    ]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    print("\nAll clients finished.")


if __name__ == "__main__":
    main()