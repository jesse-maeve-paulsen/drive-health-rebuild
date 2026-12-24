"""Fleet replay: run agent.evaluate() day by day over the Backblaze drives."""

from collections import deque

import pandas as pd

from agent import ATA_IDS, WINDOW_DAYS, evaluate

hist = pd.read_csv("history.csv", parse_dates=["date"])
hist = hist.sort_values(["serial_number", "date"])  # each drive, in date order

first_critical = {}  # serial -> first day it went CRITICAL
fail_day = {}        # serial -> day it failed
group = {}           # serial -> "failed" or "healthy"

for serial, rows in hist.groupby("serial_number"):
    window = deque()  # this drive's readings from the last 14 days
    for row in rows.to_dict("records"):  # one row (one day) at a time
        counters = {f"smart_{i}": row[f"smart_{i}_raw"] for i in ATA_IDS}

        # drop readings older than 14 days from the front
        while window and (row["date"] - window[0][0]).days > WINDOW_DAYS:
            window.popleft()
        baseline = window[0][1] if window else None  # oldest = ~14 days ago

        summary = {"kind": "ata", "passed": True, "counters": counters}
        level, reasons = evaluate(summary, baseline)  # the SAME rule as the agent
        window.append((row["date"], counters))       # remember today

        if level == "CRITICAL" and serial not in first_critical:
            first_critical[serial] = row["date"]
        if row["failure"] == 1:
            fail_day[serial] = row["date"]
    group[serial] = rows["group"].iloc[0]

# --- results ---
failed = [s for s in group if group[s] == "failed" and s in fail_day]
healthy = [s for s in group if group[s] == "healthy"]

leads = []  # days of warning for each failed drive that was caught
for s in failed:
    if s in first_critical and first_critical[s] <= fail_day[s]:
        leads.append((fail_day[s] - first_critical[s]).days)

early = sum(1 for d in leads if d >= 7)
false_alarms = sum(1 for s in healthy if s in first_critical)

print(f"replayed {len(hist):,} daily readings from {len(group):,} drives")
print(f"failed drives: {len(failed)}")
print(f"  CRITICAL before failure: {len(leads)} ({len(leads) / len(failed) * 100:.0f}%)")
print(f"  CRITICAL 7+ days early:  {early} ({early / len(failed) * 100:.0f}%)")
print(f"  median warning time:     {pd.Series(leads).median():.0f} days")
print(f"healthy drives that went CRITICAL: {false_alarms} of {len(healthy)} "
      f"({false_alarms / len(healthy) * 100:.1f}%)")
