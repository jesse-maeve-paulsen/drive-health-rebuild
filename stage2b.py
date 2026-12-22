
# drive errors that don't grow are usable
# history file (failed + healthy), test rules, chart

import glob
import pandas as pd

files = sorted(glob.glob("data/*.csv"))

files = sorted(glob.glob("data/*.csv"))
smart = ["smart_5_raw", "smart_187_raw", "smart_188_raw", "smart_197_raw", "smart_198_raw"]
cols = ["date", "serial_number", "model", "failure", "smart_9_raw"] + smart

hdd_models = pd.read_csv("afr_by_model.csv")["model"]

# serial numbers of failed
failed_parts = []
for f in files:
    df = pd.read_csv(f, usecols=["serial_number", "model", "failure"])
    failed_parts.append(df[df["failure"] == 1])
failed = pd.concat(failed_parts)
failed_serials = set(failed[failed["model"].isin(hdd_models)]["serial_number"])

# rand sample
last = pd.read_csv(files[-1], usecols=["serial_number", "model"])
pool = last[last["model"].isin(hdd_models) & ~last["serial_number"].isin(failed_serials)]
healthy_serials = set(pool["serial_number"].sample(5000, random_state=42))

# daily reading
keep = failed_serials | healthy_serials #union
hist_parts = []
for f in files:
    df = pd.read_csv(f, usecols=cols)
    hist_parts.append(df[df["serial_number"].isin(keep)])
hist = pd.concat(hist_parts)

hist[smart] = hist[smart].fillna(0) # not reported as 0

hist["group"] = hist["serial_number"].isin(failed_serials).map({True: "failed", False: "healthy"})
hist.to_csv("history.csv", index=False) # save without row num

print(len(hist), "rows saved")
print(hist["group"].value_counts())
    
