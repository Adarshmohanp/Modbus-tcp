from pymodbus.client import ModbusTcpClient

SERVERS = [
    {"name": "PLC-1", "host": "127.0.0.1", "port": 5020, "unit": 1},
    {"name": "PLC-2", "host": "127.0.0.1", "port": 5021, "unit": 1},
    {"name": "PLC-3", "host": "127.0.0.1", "port": 5022, "unit": 1},
]


def choose_server():
    print("\nAvailable servers:")
    for i, s in enumerate(SERVERS, start=1):
        print(f"  {i}. {s['name']} ({s['host']}:{s['port']})")
    print("  0. Quit")
    while True:
        choice = input("Select server number: ").strip()
        if choice == "0":
            return None
        if choice.isdigit() and 1 <= int(choice) <= len(SERVERS):
            return SERVERS[int(choice) - 1]
        print("Invalid choice, try again.")


def choose_action():
    print("\nActions:")
    print("  1. Read holding registers")
    print("  2. Write single holding register")
    print("  3. Read input registers")
    print("  4. Read coils")
    print("  5. Write single coil")
    print("  0. Back to server selection")
    return input("Select action number: ").strip()


def ask_int(prompt, default=None):
    while True:
        raw = input(prompt).strip()
        if raw == "" and default is not None:
            return default
        if raw.lstrip("-").isdigit():
            return int(raw)
        print("Please enter a whole number.")


def do_action(client, unit, action):
    if action == "1":
        addr = ask_int("Start address [0]: ", 0)
        count = ask_int("How many registers [5]: ", 5)
        rr = client.read_holding_registers(address=addr, count=count, slave=unit)
        if rr.isError():
            print(f"Error: {rr}")
        else:
            print(f"Holding registers {addr}..{addr+count-1}: {rr.registers}")

    elif action == "2":
        addr = ask_int("Address to write: ")
        val = ask_int("Value to write: ")
        wr = client.write_register(address=addr, value=val, slave=unit)
        if wr.isError():
            print(f"Error: {wr}")
        else:
            print(f"Wrote {val} to holding register {addr}.")

    elif action == "3":
        addr = ask_int("Start address [0]: ", 0)
        count = ask_int("How many registers [5]: ", 5)
        rr = client.read_input_registers(address=addr, count=count, slave=unit)
        if rr.isError():
            print(f"Error: {rr}")
        else:
            print(f"Input registers {addr}..{addr+count-1}: {rr.registers}")

    elif action == "4":
        addr = ask_int("Start address [0]: ", 0)
        count = ask_int("How many coils [8]: ", 8)
        rc = client.read_coils(address=addr, count=count, slave=unit)
        if rc.isError():
            print(f"Error: {rc}")
        else:
            print(f"Coils {addr}..{addr+count-1}: {rc.bits[:count]}")

    elif action == "5":
        addr = ask_int("Coil address to write: ")
        val = ask_int("Value (1=ON, 0=OFF): ")
        wc = client.write_coil(address=addr, value=bool(val), slave=unit)
        if wc.isError():
            print(f"Error: {wc}")
        else:
            print(f"Wrote {'ON' if val else 'OFF'} to coil {addr}.")

    else:
        print("Unknown action.")


def main():
    print("=== Modbus TCP Interactive Client ===")
    while True:
        server = choose_server()
        if server is None:
            print("Goodbye.")
            break

        client = ModbusTcpClient(server["host"], port=server["port"], timeout=3)
        if not client.connect():
            print(f"Could not connect to {server['name']}. Is the server running?")
            continue
        print(f"Connected to {server['name']}.")

        try:
            while True:
                action = choose_action()
                if action == "0":
                    break
                do_action(client, server["unit"], action)
        finally:
            client.close()
            print(f"Disconnected from {server['name']}.")


if __name__ == "__main__":
    main()