import json
import time
from pymodbus.client import ModbusTcpClient


def load_config(path="config.json"):
    with open(path) as f:
        return json.load(f)


def validate(cfg):
    """Enforce the rule: slave_id unique within a gateway, may repeat across gateways."""
    for gw in cfg["gateways"]:
        ids = [s["slave_id"] for s in gw["slaves"]]
        dups = {i for i in ids if ids.count(i) > 1}
        if dups:
            raise ValueError(f"Duplicate slave_id {dups} on {gw['ip']}:{gw['port']}")
    print("[OK] Config validated: no duplicate slave IDs within any gateway.\n")


def poll_once(cfg):
    start = cfg.get("register_start", 0)
    count = cfg.get("register_count", 5)

    for gw in cfg["gateways"]:
        # ONE socket per gateway IP, reused for all its slaves
        client = ModbusTcpClient(gw["ip"], port=gw["port"])
        if not client.connect():
            print(f"[FAIL] Cannot connect to {gw['ip']}:{gw['port']}")
            continue

        print(f"Gateway {gw['ip']}:{gw['port']}")
        for s in gw["slaves"]:
            # slave=... sets the Modbus Unit ID -> routes to the right server behind this IP
            rr = client.read_holding_registers(address=start, count=count, slave=s["slave_id"])
            if rr.isError():
                print(f"   slave {s['slave_id']:>2} ({s['name']}): ERROR {rr}")
            else:
                print(f"   slave {s['slave_id']:>2} ({s['name']}): {rr.registers}")
        client.close()
        print()


def main():
    cfg = load_config()
    validate(cfg)

    interval = cfg.get("poll_interval_seconds", 3)
    print(f"Polling every {interval}s. Press Ctrl+C to stop.\n")
    try:
        while True:
            print("=" * 50)
            poll_once(cfg)
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nClient stopped.")


if __name__ == "__main__":
    main()