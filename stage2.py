import glob
import pandas as pd

files = sorted(glob.glob("data/*.csv"))
smart =["smart_5_raw", "smart_187_raw", 
        "smart_188_raw", "smart_197_raw", "smart_198_raw"]
cols = ["date", "serial_number", "model", "failure"] + smart

afr = pd.read_csv("afr_by_model.csv") # stage 1
hdd_models = afr["model"]

# V2

failed_parts = []
for f in files: # drive that have failed, row on day it died
    df = pd.read_csv(f, usecols=cols)
    failed_parts.append(df[df["failure"] == 1])
failed = pd.concat(failed_parts)
failed = failed[failed["model"].isin(hdd_models)] # cross check, keep rows that failed are are in hdd

# hard drives that are healthy running on last day that didn't fail
last = pd.read_csv(files[-1], usecols=cols) # ones still running on last day
healthy = last[last["model"].isin(hdd_models) & ~last["serial_number"].isin(failed["serial_number"])]

print("failed drives:", len(failed))
print("healthy drives:", len(healthy))


for s in smart: # % above 0, failed v. healthy
    f_pct = (failed[s] > 0).mean() * 100
    h_pct = (healthy[s] > 0).mean() * 100
    print(f"{s:15}  failed {f_pct:5.1f}%   healthy {h_pct:5.1f}%")

f_any = (failed[smart] > 0).any(axis=1).mean() * 100 # across row, did any fail, if so score with 1 and take percent
h_any = (healthy[smart] > 0).any(axis=1).mean() * 100 # ^ opposite, should add to 100%
print(f"{'any of the 5':15}  failed {f_any:5.1f}%   healthy {h_any:5.1f}%")

# V3

# how early do they show a warning (failed drive)
failed_serials = set(failed["serial_number"])

hist_parts = []
for f in files:
    df = pd.read_csv(f, usecols=cols)
    hist_parts.append(df[df["serial_number"].isin(failed_serials)])
hist = pd.concat(hist_parts)

hist["date"] = pd.to_datetime(hist["date"]) # date in number
fail_day = pd.to_datetime(failed.groupby("serial_number")["date"].max())
hist["days_before"] = (hist["serial_number"].map(fail_day) - hist["date"]).dt.days
hist["flag"] = (hist[smart] > 0).any(axis=1)

lead = hist.groupby("days_before")["flag"].mean() * 100
for d in [60,30,14,7,3,1,0]:
    print(f"{d:2} days before failure: {lead[d]:.1f}% already flagged")

""" check : V1
df = pd.read_csv(files[0], usecols=cols)
failed = df[df["failure"] == 1]
healthy = df[df["failure"] == 0]

print("failed drives on day 1", len(failed))
print(failed,)
print("% of drives with smart_5 above 0:")
print("failed:", (failed["smart_5_raw"] > 0).mean() * 100)
print("healthy:", (healthy["smart_5_raw"] > 0).mean() * 100)
"""
