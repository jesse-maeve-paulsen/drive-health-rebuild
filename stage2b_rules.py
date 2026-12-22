import pandas as pd

smart = ["smart_5_raw", "smart_187_raw", "smart_188_raw", "smart_197_raw", "smart_198_raw"]
LEAD = 7      # decision day =7 days before the end
WINDOW = 14   # compare with 14 days before this

hist = pd.read_csv("history.csv", parse_dates=["date"])

# days before its own last day is each row
last_date = hist.groupby("serial_number")["date"].transform("max")
hist["days_to_end"] = (last_date - hist["date"]).dt.days

now = hist[hist["days_to_end"] == LEAD].set_index("serial_number")
past = hist[hist["days_to_end"] == LEAD + WINDOW].set_index("serial_number")

both = now.index.intersection(past.index)
now = now.loc[both]
past = past.loc[both]

failed = now["group"] == "failed"
print("drives with both readings:", failed.sum(), "failed,", (~failed).sum(), "healthy")

cur = now[smart]
prev = past[smart]

rules = {
    "Any > 0":            (cur > 0).any(axis=1),
    "Any grew (14d)":     (cur - prev > 0).any(axis=1),
    "197/198 > 0":        (now["smart_197_raw"] > 0) | (now["smart_198_raw"] > 0),
    "Any > 0 and age>5y": (cur > 0).any(axis=1) & (now["smart_9_raw"] / 8760 > 5),
    "Total >= 10":        cur.sum(axis=1) >= 10,
}
rules["Grew OR 197/198"] = rules["Any grew (14d)"] | rules["197/198 > 0"]

N_F = 1522      # real failures in the fleet
N_H = 351342    # real healthy drives in the fleet

print()
for name, r in rules.items():
    caught_pct = r[failed].mean() * 100
    healthy_pct = r[~failed].mean() * 100
    caught = r[failed].mean() * N_F
    false_alarms = r[~failed].mean() * N_H
    print(f"{name:20} caught {caught_pct:5.1f}%   healthy flagged {healthy_pct:5.2f}%   "
          f"false alarms per failure {false_alarms / caught:5.1f}")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 5))
for name, r in rules.items():
    caught_pct = r[failed].mean() * 100
    fa = (r[~failed].mean() * N_H) / (r[failed].mean() * N_F)
    ax.scatter(fa, caught_pct, color="firebrick")
    ax.annotate(name, (fa, caught_pct), textcoords="offset points", xytext=(6, 4))
ax.set_xlabel("False alarms per real failure (lower = cheaper)")
ax.set_ylabel("% of failures caught 7+ days early (higher = safer)")
ax.set_title("Alert rule trade-off")
ax.grid(alpha=0.3)
plt.tight_layout()
plt.savefig("rule_tradeoff.png", dpi=150)
print("saved chart")
