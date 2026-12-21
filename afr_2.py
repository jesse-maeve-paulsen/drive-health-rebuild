import glob
import pandas as pd

files = sorted(glob.glob("data/*.csv")) # sort files by date

daily = []

for f in files: # parse through each day of files
	df = pd.read_csv(f, usecols=["model", "failure", "capacity_bytes"]) # only use model and failure columns of the csv file and make a table
	per_model = df.groupby("model").agg(
		drive_days=("failure", "count"),
		failures=("failure", "sum"),
		capacity=("capacity_bytes", "max")
	) # group by model; create a count and sum of failures
	daily.append(per_model) # add to mega list

all_days = pd.concat(daily) # stack the tables
totals = all_days.groupby(level=0).agg(
	{"drive_days":"sum", "failures":"sum", "capacity":"max"}
) # group the models together and add their counts/sums
totals = totals[totals["capacity"] >= 1e12] # filter for above 1 TB drives

print(totals.sort_values("failures", ascending=False).head(10)) # descending order (big then small)
print("total drive-days:", totals["drive_days"].sum())
print("total failures:", totals["failures"].sum())

totals["afr_pct"] = (totals["failures"] / (totals["drive_days"]/365)) * 100 # new column, percent of failures per drive year


totals["capacity_tb"] = (totals["capacity"] / 1e12).round() # size in TB
totals["low_conf"] = totals["failures"] < 20 # V3: added low conf column
totals.to_csv("afr_by_model.csv")

big = totals[totals["drive_days"] >= 50000] # truncate minimal data models
big = big.sort_values("afr_pct", ascending=False) # descending order 

show = ["capacity_tb", "drive_days", "failures", "afr_pct", "low_conf"]
print("Worst 5:")
print(big.head(5)[show].round(2))
print("Best 5:") 
# V1_fixed: includes SSD boot drives, needs to be removed
# V2_fixed: includes low confidence drives with minimal failures which is likely inaccurate
print(big.tail(5)[show].round(2))

fleet_afr = (totals["failures"].sum() / (totals["drive_days"].sum() / 365)) * 100
print("fleet AFR%:", round(fleet_afr, 2))





#Stage 1.2 (charting)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plot = big.sort_values("afr_pct") #ascending
colors = ["gray" if lc else "steelblue" for lc in plot["low_conf"]]

fig, ax = plt.subplots(figsize=(9,8))
ax.barh(plot.index, plot["afr_pct"], color=colors)
ax.axvline(fleet_afr, color="black", linestyle="--", label="fleet average")
ax.set_xlabel("Annualized failure rate (%)")
ax.set_title("HDD failure rate by model (gray = under 20 failures)")
ax.legend()
fig.tight_layout()
fig.savefig("afr_by_model.png", dpi=150)
print("successfully saved chart")
