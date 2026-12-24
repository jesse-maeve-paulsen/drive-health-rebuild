import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

STATE_FILE = Path("state.json")
WINDOW_DAYS = 14   # "rising" = higher than ~14 days ago
KEEP_DAYS = 30     # forget readings older than this

ATA_IDS = [5, 187, 188, 197, 198]  # the 5 HDD error counters
LOG_FILE = Path("alerts.log")
LEVELS = {"OK": 0, "WARNING": 1, "CRITICAL": 2}   # level -> exit code


def parse_smart(data):

    summary = {
        "model": data.get("model_name", "unknown"),
        "serial": data.get("serial_number", "unknown"),
        "passed": data.get("smart_status", {}).get("passed", True)        
    }

    nvme = data.get("nvme_smart_health_information_log")
    if nvme: # NVMe SDD
        summary["kind"] = "nvme"
        summary["age_hours"] = nvme.get("power_on_hours", 0)
        summary["counters"] = {"media_errors": nvme.get("media_errors", 0)}
        summary["critical_warning"] = nvme.get("critical_warning", 0)
        summary["wear_pct"] = nvme.get("percentage_used", 0)
        summary["spare"] = nvme.get("available_spare", 100)
        summary["spare_threshold"] = nvme.get("available_spare_threshold", 0)
    else: # SATA hard drive
        table = data.get("ata_smart_attributes", {}).get("table", [])
        raw = {}
        for attr in table:  # each attr is one SMART counter
            raw[attr["id"]] = attr["raw"]["value"]
        summary["kind"] = "ata"
        summary["age_hours"] = raw.get(9, 0)  # counter 9 = power-on hours
        counters = {}
        for i in ATA_IDS:
            counters[f"smart_{i}"] = raw.get(i, 0)
        summary["counters"] = counters

    return summary



# --- real SSD ---
with open("smart_sample.json", encoding="utf-8-sig") as f:
    data = json.load(f)

# --- fake hard drive - to test the HDD part ---
fake_hdd = {
    "model_name": "TEST HDD",
    "serial_number": "X1",
    "smart_status": {"passed": True},
    "ata_smart_attributes": {"table": [
        {"id": 5, "raw": {"value": 8}},
        {"id": 9, "raw": {"value": 43800}},
        {"id": 197, "raw": {"value": 2}},
    ]},
}


def evaluate(summary, baseline):
    """Decide OK / WARNING / CRITICAL, and list the reasons.

    baseline = this drive's counters from ~14 days ago,
    or None if there's no older reading yet.
    """
    counters = summary["counters"]
    reasons = []

    # --- CRITICAL checks ---
    if not summary["passed"]:
        reasons.append("drive's own health check FAILED")
    if baseline is not None:
        for name, value in counters.items():
            old = baseline.get(name, 0)
            if value > old:
                reasons.append(f"{name} rising ({old} -> {value})")
    if summary["kind"] == "nvme":
        if summary["critical_warning"] != 0:
            reasons.append(f"critical_warning = {summary['critical_warning']}")
        if summary["spare"] < summary["spare_threshold"]:
            reasons.append("spare capacity below threshold")
    if reasons:
        return "CRITICAL", reasons

    # --- WARNING checks ---
    for name, value in counters.items():
        if value > 0:
            reasons.append(f"{name} = {value}")
    if summary["kind"] == "nvme" and summary["wear_pct"] >= 90:
        reasons.append(f"wear {summary['wear_pct']}% used")
    if reasons:
        return "WARNING", reasons

    return "OK", []


def load_state():
    """Read past readings from state.json (empty if it doesn't exist yet)."""
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {}


def save_state(state):
    """Write all readings back to state.json."""
    STATE_FILE.write_text(json.dumps(state, indent=1))


def pick_baseline(history, now):
    """Return the oldest reading from the last 14 days, or None."""
    for entry in history:  # history is oldest first
        age_days = (now - datetime.fromisoformat(entry["time"])).days
        if age_days <= WINDOW_DAYS:
            return entry["counters"]
    return None


def check_one(summary):
    """Check one drive: compare with its past, decide, remember today."""
    now = datetime.now(timezone.utc)
    state = load_state()
    history = state.get(summary["serial"], [])  # this drive's past readings

    level, reasons = evaluate(summary, pick_baseline(history, now))

    history.append({"time": now.isoformat(), "counters": summary["counters"]})
    kept = []
    for entry in history:  # drop readings older than 30 days
        if (now - datetime.fromisoformat(entry["time"])).days <= KEEP_DAYS:
            kept.append(entry)
    state[summary["serial"]] = kept
    save_state(state)

    return level, reasons


def log_result(summary, level, reasons):
    """Add one JSON line to alerts.log describing this check."""
    record = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "serial": summary["serial"],
        "model": summary["model"],
        "kind": summary["kind"],
        "level": level,
        "reasons": reasons,
        "age_years": round(summary["age_hours"] / 8760, 2),
    }
    with LOG_FILE.open("a") as f:
        f.write(json.dumps(record) + "\n")


def main():
    """Read options, check the drive, log it, exit with the right code."""
    parser = argparse.ArgumentParser(description="SMART drive health agent")
    parser.add_argument("--json", required=True,
                        help="a saved `smartctl -a -j` file")
    args = parser.parse_args()

    with open(args.json, encoding="utf-8-sig") as f:
        data = json.load(f)

    summary = parse_smart(data)
    level, reasons = check_one(summary)
    log_result(summary, level, reasons)

    age = round(summary["age_hours"] / 8760, 2)
    message = f"[{level}] {summary['model']} ({summary['kind']}), age {age} y"
    if reasons:
        message += " - " + "; ".join(reasons)
    print(message)

    sys.exit(LEVELS[level])


if __name__ == "__main__":
    main()
