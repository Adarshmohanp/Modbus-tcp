"""
relay_simulator.py

Simulates a protection relay exposed over Modbus TCP.
This plays the role of the SERVER (slave) — the same role your real
protection relay will play once you move to actual hardware.

Register map (this is YOUR made-up map for practice — a real relay
would come with its own map in its manual):

Coils (0xxxx) - read/write bits, control commands
  0 : Breaker close command   (write 1 to close breaker)
  1 : Breaker trip command    (write 1 to trip/open breaker)

Discrete Inputs (1xxxx) - read-only bits, status
  0 : Breaker closed status   (1 = closed, 0 = open)
  1 : Relay healthy           (1 = healthy)

Input Registers (3xxxx) - read-only 16-bit, live measurements
  0 : Phase A current  (value x10, e.g. 1234 = 123.4 A)
  1 : Phase B current  (value x10)
  2 : Phase C current  (value x10)
  3 : Bus voltage       (value x10, e.g. 4157 = 415.7 V)

Holding Registers (4xxxx) - read/write 16-bit, settings
  0 : Overcurrent pickup setting (value x10, e.g. 1500 = 150.0 A)
  1 : Trip time delay setting    (value x10 seconds, e.g. 50 = 5.0 s)
"""

import logging
import random
import threading
import time

from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusSlaveContext,
    ModbusServerContext,
)
from pymodbus.server import StartTcpServer

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("relay_simulator")

HOST = "127.0.0.1"
PORT = 5020  # using 5020 instead of the standard 502 since 502 needs root privileges


def build_context():
    # Each data block is initialized with starting values.
    # ModbusSequentialDataBlock(starting_address, values_list)
    coils = ModbusSequentialDataBlock(0, [0, 0])              # breaker close / trip commands
    discrete_inputs = ModbusSequentialDataBlock(0, [1, 1])    # breaker closed=1, relay healthy=1
    input_registers = ModbusSequentialDataBlock(0, [1200, 1195, 1210, 4157])  # currents + voltage
    holding_registers = ModbusSequentialDataBlock(0, [1500, 50])  # pickup=150.0A, delay=5.0s

    slave_context = ModbusSlaveContext(
        di=discrete_inputs,
        co=coils,
        hr=holding_registers,
        ir=input_registers,
        zero_mode=True,  # addresses passed in are used as-is (no +1 shift)
    )
    return ModbusServerContext(slaves=slave_context, single=True), slave_context


def simulate_relay_behavior(slave_context):
    """
    Background thread that makes the simulation feel alive:
    - Slightly varies the current readings every second, like real load fluctuation.
    - Watches the coils: if 'trip' coil is written 1, opens the breaker status.
      If 'close' coil is written 1, closes the breaker status.
    - Also checks the current against the pickup setting, and trips
      automatically if current exceeds it (mimicking real protection logic).
    """
    while True:
        time.sleep(1)

        # --- fluctuate live current readings (input registers 0-2) ---
        base_currents = [1200, 1195, 1210]
        noisy = [max(0, c + random.randint(-15, 15)) for c in base_currents]
        slave_context.setValues(4, 0, noisy)  # function code 4 = input registers

        # --- read current breaker command coils (function code 1) ---
        close_cmd, trip_cmd = slave_context.getValues(1, 0, count=2)

        # --- read current breaker status discrete input (function code 2) ---
        breaker_closed = slave_context.getValues(2, 0, count=1)[0]

        if trip_cmd == 1:
            breaker_closed = 0
            log.info("Breaker TRIP command received -> breaker OPEN")
        elif close_cmd == 1:
            breaker_closed = 1
            log.info("Breaker CLOSE command received -> breaker CLOSED")

        # --- protection logic: auto-trip if current exceeds pickup setting ---
        pickup_setting = slave_context.getValues(3, 0, count=1)[0]  # function code 3 = holding
        if max(noisy) > pickup_setting and breaker_closed == 1:
            breaker_closed = 0
            log.warning(
                f"OVERCURRENT detected ({max(noisy)/10:.1f} A > "
                f"{pickup_setting/10:.1f} A pickup) -> auto-trip!"
            )

        slave_context.setValues(2, 0, [breaker_closed])  # update discrete input status

        # reset momentary command coils back to 0 (like a real momentary pushbutton)
        slave_context.setValues(1, 0, [0, 0])


def main():
    context, slave_context = build_context()

    sim_thread = threading.Thread(
        target=simulate_relay_behavior, args=(slave_context,), daemon=True
    )
    sim_thread.start()

    log.info(f"Starting simulated relay Modbus TCP server on {HOST}:{PORT}")
    StartTcpServer(context=context, address=(HOST, PORT))


if __name__ == "__main__":
    main()