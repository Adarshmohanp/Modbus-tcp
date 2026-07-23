"""
relay_client.py

This plays the role of the CLIENT (master) — the same role your
computer will play when talking to the real protection relay.

Run relay_simulator.py in one terminal, then run this script in another.
"""

import time
from pymodbus.client import ModbusTcpClient

HOST = "127.0.0.1"
PORT = 5020


def print_status(client):
    """Read every register type and print a human-readable status,
    exactly like a real SCADA polling cycle would."""

    # --- Read Discrete Inputs (function code 0x02): breaker status, relay health ---
    di = client.read_discrete_inputs(address=0, count=2)
    breaker_closed, relay_healthy = di.bits[0], di.bits[1]

    # --- Read Input Registers (function code 0x04): live measurements ---
    ir = client.read_input_registers(address=0, count=4)
    ia, ib, ic, v = ir.registers

    # --- Read Holding Registers (function code 0x03): settings ---
    hr = client.read_holding_registers(address=0, count=2)
    pickup, delay = hr.registers

    print("-" * 50)
    print(f"Breaker status : {'CLOSED' if breaker_closed else 'OPEN'}")
    print(f"Relay healthy  : {relay_healthy}")
    print(f"Phase A current: {ia / 10:.1f} A")
    print(f"Phase B current: {ib / 10:.1f} A")
    print(f"Phase C current: {ic / 10:.1f} A")
    print(f"Bus voltage    : {v / 10:.1f} V")
    print(f"Pickup setting : {pickup / 10:.1f} A")
    print(f"Trip delay     : {delay / 10:.1f} s")


def main():
    client = ModbusTcpClient(HOST, port=PORT)
    if not client.connect():
        print("Could not connect to relay simulator. Is relay_simulator.py running?")
        return

    print("Connected to simulated relay.\n")

    # 1) Poll initial status
    print_status(client)

    # 2) Write Single Register (function code 0x06): lower the pickup setting
    #    so we can demonstrate an auto-trip on the next poll cycle.
    print("\n>>> Writing new pickup setting: 100.0 A (function code 0x06)")
    client.write_register(address=0, value=1000)
    time.sleep(2)
    print_status(client)

    # 3) Write Single Coil (function code 0x05): send a manual CLOSE command
    print("\n>>> Sending breaker CLOSE command (function code 0x05)")
    client.write_coil(address=0, value=True)
    time.sleep(2)
    print_status(client)

    # 4) Write Single Coil: send a manual TRIP command
    print("\n>>> Sending breaker TRIP command (function code 0x05)")
    client.write_coil(address=1, value=True)
    time.sleep(2)
    print_status(client)

    # 5) Restore pickup setting back to normal (150.0 A) and close breaker again
    print("\n>>> Restoring pickup setting to 150.0 A and closing breaker")
    client.write_register(address=0, value=1500)
    client.write_coil(address=0, value=True)
    time.sleep(2)
    print_status(client)

    client.close()


if __name__ == "__main__":
    main()