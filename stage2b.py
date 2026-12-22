"""Stage 2.5, part 1: build the history file used to test alert rules.

Collects every daily SMART reading for every failed hard drive plus a
random sample of 5,000 healthy hard drives, and saves it as
history.csv, so the rule tests (stage2b_rules.py) load in seconds.

all ~351,000 healthy drives x 91 days is ~32 million rows,
too much memory. 5,000 random drives behave like the whole group so a sample is used.

Input:
    data/*.csv          one Backblaze file per day (91 days, Q2 2026)
    afr_by_model.csv    from Stage 1; lists the hard-drive models only
Output:
    history.csv         one row per drive per day (git-ignored: large)
"""

import glob
import pandas as pd


# Settings. ALL_CAPS names mean "a constant that doesn't change".
SMART = ["smart_5_raw", "smart_187_raw", "smart_188_raw",
         "smart_197_raw", "smart_198_raw"]  # the 5 error counters
# smart_9_raw = power-on hours (the drive's age), used by one rule.
COLS = ["date", "serial_number", "model", "failure", "smart_9_raw"] + SMART
HEALTHY_SAMPLE = 5000
SEED = 42  # fixed random seed: the same 5,000 drives on every run

files = sorted(glob.glob("data/*.csv"))  # 91 daily files, in date order

# Hard-drive models only: Stage 1 saved them after removing the SSDs.
hdd_models = pd.read_csv("afr_by_model.csv")["model"]


# --- 1. Find every failed hard drive's serial number ------------------
failed_parts = []
for f in files:
    # Only 3 columns are needed here, which keeps this loop fast.
    df = pd.read_csv(f, usecols=["serial_number", "model", "failure"])
    failed_parts.append(df[df["failure"] == 1])  # rows where it died
failed = pd.concat(failed_parts)
failed = failed[failed["model"].isin(hdd_models)]  # hard drives only
failed_serials = set(failed["serial_number"])  # set = fast "is X in it?"


# --- 2. Pick 5,000 random healthy hard drives from the last day -------
last = pd.read_csv(files[-1], usecols=["serial_number", "model"])
is_hdd = last["model"].isin(hdd_models)
never_failed = ~last["serial_number"].isin(failed_serials)  # ~ = not
pool = last[is_hdd & never_failed]  # every healthy hard drive
healthy_serials = set(pool["serial_number"].sample(HEALTHY_SAMPLE,
                                                   random_state=SEED))

# --- 3. Collect every daily reading for those drives ------------------
keep = failed_serials | healthy_serials  # | on sets = union (either one)
hist_parts = []
for f in files:
    df = pd.read_csv(f, usecols=COLS)
    hist_parts.append(df[df["serial_number"].isin(keep)])
hist = pd.concat(hist_parts)  # stack the 91 days into one table

# Some models don't report every counter (empty = NaN); treat it as 0.
hist[SMART] = hist[SMART].fillna(0)
# Label each row: True -> "failed", False -> "healthy".
is_failed = hist["serial_number"].isin(failed_serials)
hist["group"] = is_failed.map({True: "failed", False: "healthy"})

hist.to_csv("history.csv", index=False)  # index=False: no row numbers

print(len(hist), "rows saved")
print(hist["group"].value_counts())  # rows per label
