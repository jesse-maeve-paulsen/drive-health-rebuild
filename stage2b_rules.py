"""Stage2b_rules: compare alert rules for predicting hard-drive failure.


Which rule catches failing drives early, with flagging a minimal amount of healthy ones

Every rule must decide 7 days before the last day to test prediction


Input: 
    history.csv (from stage2b.py): daily SMART readings for every failed hard drive + 5000 random healthy

Output: 
    print: comparison table
    figure: rule_tradeoff.png
"""


import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Settings.
SMART = ["smart_5_raw", "smart_187_raw", "smart_188_raw", "smart_197_raw", "smart_198_raw"]
LEAD = 7      # decision day =7 days before the end
WINDOW = 14   # compare with 14 days before decision (21 before end)
N_F = 1522      # real failures in the fleet
N_H = 351342    # real healthy drives in the fleet


# --- 1. Load the history ---
# One row = one drive on one day; turn the "date" text into real dates
hist = pd.read_csv("history.csv", parse_dates=["date"])


# --- 2. Days before its own last day in each row ---
# every row has its last date
last_date = hist.groupby("serial_number")["date"].transform("max")
# time delta in days (whole number)
hist["days_to_end"] = (last_date - hist["date"]).dt.days


# --- 3. Two readings (7,21) per drive ---
# SN as row label so 'now' (7 days prior) and 'past' (21 days prior) can be lined up
now = hist[hist["days_to_end"] == LEAD].set_index("serial_number")
past = hist[hist["days_to_end"] == LEAD + WINDOW].set_index("serial_number")

# keep drives that have both readings
both = now.index.intersection(past.index)
now = now.loc[both]
past = past.loc[both] 

# True or False per drive
failed = now["group"] == "failed" # if entry in now is failed, put as True
print("drives with both readings:", failed.sum(), "failed,", (~failed).sum(), "healthy")


# --- 4. The rules ---
# each rule gives True/False per drive (True=alarm)
cur = now[SMART] # counters on LEAD day
prev = past[SMART] # counters on WINDOW + LEAD day

rules = {
    # any counter above 0 today
    "Any > 0":            (cur > 0).any(axis=1),
    # check if any of the 5 error counters went up
    "Any grew (14d)":     (cur - prev > 0).any(axis=1),
    # check if either of thi wae two strongest counters is above 0
    "197/198 > 0":        (now["smart_197_raw"] > 0) | (now["smart_198_raw"] > 0),
    # any counter above 0 AND older than 5 years
    "Any > 0 and age>5y": (cur > 0).any(axis=1) & (now["smart_9_raw"] / 8760 > 5),
    # check if the total error count across the 5 added up to 10 or more
    "Total >= 10":        cur.sum(axis=1) >= 10,
}
# combined rule ^
rules["Grew OR 197/198"] = rules["Any grew (14d)"] | rules["197/198 > 0"]


# --- 5. Score each rule ---
# shares -> real fleet | counts -> cost per catch
scores = {}
print()
for name, r in rules.items():  # .items() gives (name, value) pairs
    caught_pct = r[failed].mean() * 100     # % of failures caught
    healthy_pct = r[~failed].mean() * 100   # % of healthy flagged
    caught = r[failed].mean() * N_F         # real failures caught
    false_alarms = r[~failed].mean() * N_H  # real healthy drives flagged
    per_failure = false_alarms / caught     # cost of each real catch
    scores[name] = (per_failure, caught_pct)  # saved for the chart
    print(f"{name:20} caught {caught_pct:5.1f}%   "
          f"healthy flagged {healthy_pct:5.2f}%   "
          f"false alarms per failure {per_failure:5.1f}")


# --- 6. Chart the trade-off ---
# x = false alarms per failure
# y = % of failures caught (up = safer)
# best is top-left
fig, ax = plt.subplots(figsize=(9, 5))  # fig = image, ax = plot area
for name, (per_failure, caught_pct) in scores.items():
    ax.scatter(per_failure, caught_pct, color="firebrick")  # the dot
    ax.annotate(name, (per_failure, caught_pct),  # its label, nudged
                textcoords="offset points", xytext=(6, 4))
ax.set_xlim(0, 32)  # leave room so the right-most label isn't cut off
ax.set_xlabel("False alarms per real failure (lower = cheaper)")
ax.set_ylabel("% of failures caught 7+ days early (higher = safer)")
ax.set_title("Alert rule trade-off")
ax.grid(alpha=0.3)  # light grid lines; alpha = transparency
plt.tight_layout()  # adjust spacing so labels fit
plt.savefig("rule_tradeoff.png", dpi=150)
print("saved chart")
