"""Stage 2: wqhich SMART counters warn that a hard drive will fail?

Are the 5 SMART error counters above 0 much more often in
drives that failed than in healthy ones, and how early does that show?

Input:
    data/*.csv          one Backblaze file per day (91 days, Q2 2026)
    afr_by_model.csv    from Stage 1; lists the hard-drive models only
Output:
    print:  % above 0 per counter (failed vs healthy), warning lead
            time, and how many alarms are real (precision)
    charts: smart_failed_vs_healthy.png, warning_lead_time.png
"""

import glob

import pandas as pd
import matplotlib
matplotlib.use("Agg")  # Save charts to files; WSL has no screen.
import matplotlib.pyplot as plt  # noqa: E402 (must come after use())


# Settings. ALL_CAPS names mean "a constant that doesn't change".
SMART = ["smart_5_raw", "smart_187_raw", "smart_188_raw",
         "smart_197_raw", "smart_198_raw"]  # the 5 error counters
COLS = ["date", "serial_number", "model", "failure"] + SMART  # + joins
LEAD_DAYS = [60, 30, 14, 7, 3, 1, 0]  # days-before-failure to print

files = sorted(glob.glob("data/*.csv"))  # 91 daily files, in date order

# Hard-drive models only: Stage 1 saved them after removing the SSDs.
hdd_models = pd.read_csv("afr_by_model.csv")["model"]


# --- 1. Failed drives: each one's row on the day it died --------------
failed_parts = []
for f in files:
    df = pd.read_csv(f, usecols=COLS)
    failed_parts.append(df[df["failure"] == 1])  # keep rows where it died
failed = pd.concat(failed_parts)  # stack the 91 days into one table
failed = failed[failed["model"].isin(hdd_models)]  # hard drives only


# --- 2. Healthy drives: running on the last day, never failed ---------
last = pd.read_csv(files[-1], usecols=COLS)  # files[-1] = last day
is_hdd = last["model"].isin(hdd_models)
never_failed = ~last["serial_number"].isin(failed["serial_number"])
healthy = last[is_hdd & never_failed]  # & = and, ~ = not

print("failed drives:", len(failed))
print("healthy drives:", len(healthy))


# --- 3. Each counter: % above 0, failed vs healthy --------------------
# (x > 0) gives True/False per drive; .mean() of True/False = the share
# that are True (True counts as 1), so x 100 = percent.
for c in SMART:
    f_pct = (failed[c] > 0).mean() * 100
    h_pct = (healthy[c] > 0).mean() * 100
    print(f"{c:15}  failed {f_pct:5.1f}%   healthy {h_pct:5.1f}%")

# Any of the 5 above 0: .any(axis=1) asks, for each row (drive), whether
# at least one of its 5 columns is True. axis=1 = look across the row.
f_any = (failed[SMART] > 0).any(axis=1).mean() * 100
h_any = (healthy[SMART] > 0).any(axis=1).mean() * 100
print(f"{'any of the 5':15}  failed {f_any:5.1f}%   healthy {h_any:5.1f}%")


# --- 4. Lead time: how early do failing drives show a warning? --------
# Collect every daily reading of the failed drives (their history).
failed_serials = set(failed["serial_number"])  # set = fast "is X in it?"
hist_parts = []
for f in files:
    df = pd.read_csv(f, usecols=COLS)
    hist_parts.append(df[df["serial_number"].isin(failed_serials)])
hist = pd.concat(hist_parts)

hist["date"] = pd.to_datetime(hist["date"])  # text -> real dates
# Each failed drive's death date, looked up by serial number.
fail_day = pd.to_datetime(failed.groupby("serial_number")["date"].max())
# .map() looks up each row's death date (like VLOOKUP); death date -
# row date = days before failure (0 = the day it died).
hist["days_before"] = (hist["serial_number"].map(fail_day)
                       - hist["date"]).dt.days
hist["flag"] = (hist[SMART] > 0).any(axis=1)  # any warning that day?

# For each "days before failure", the % of failing drives already flagged.
lead = hist.groupby("days_before")["flag"].mean() * 100
for d in LEAD_DAYS:
    print(f"{d:2} days before failure: {lead[d]:.1f}% already flagged")


# --- 5. The catch: how many alarms are real? --------------------------
# .sum() of True/False counts the Trues.
f_flag = (failed[SMART] > 0).any(axis=1).sum()   # flagged, did fail
h_flag = (healthy[SMART] > 0).any(axis=1).sum()  # flagged, were healthy
precision = f_flag / (f_flag + h_flag) * 100     # % of alarms that are real

print("flagged failed:", f_flag)
print("flagged healthy:", h_flag)
print(f"precision: {precision:.1f}% of flagged drives actually failed")
print(f"false alarms per real failure: {h_flag / f_flag:.1f}")


# --- 6. Chart 1: failed vs healthy, per counter -----------------------
names = ["5 reallocated", "187 uncorrectable", "188 timeouts",
         "197 pending", "198 offline", "any of the 5"]
# A list built by a short loop (list comprehension), + the "any" value.
failed_pcts = [(failed[c] > 0).mean() * 100 for c in SMART] + [f_any]
healthy_pcts = [(healthy[c] > 0).mean() * 100 for c in SMART] + [h_any]

# A small table: 2 columns (failed, healthy), one row per counter.
table = pd.DataFrame({"failed": failed_pcts, "healthy": healthy_pcts},
                     index=names)
ax = table.plot.barh(figsize=(9, 5), color=["firebrick", "steelblue"])
ax.set_xlabel("% of drives with counter above 0")
ax.set_title("SMART warning signs: failed vs healthy drives")
plt.tight_layout()  # adjust spacing so labels fit
plt.savefig("smart_failed_vs_healthy.png", dpi=150)
plt.close()  # finish chart 1 so chart 2 starts blank


# --- 7. Chart 2: how early the warning appears ------------------------
recent = lead[(lead.index >= 0) & (lead.index <= 60)]  # days 0 to 60
fig, ax = plt.subplots(figsize=(9, 5))  # fig = image, ax = plot area
ax.plot(recent.index, recent.values, color="firebrick",
        label="drives that failed")  # a line, not bars
ax.axhline(h_any, color="steelblue", linestyle="--",
           label="healthy drives")  # horizontal reference line
ax.invert_xaxis()  # 60 days on the left, the failure day on the right
ax.set_xlabel("Days before failure")
ax.set_ylabel("% with any warning counter above 0")
ax.set_title("How early do SMART warnings appear?")
ax.legend()
plt.tight_layout()
plt.savefig("warning_lead_time.png", dpi=150)
print("saved charts")
