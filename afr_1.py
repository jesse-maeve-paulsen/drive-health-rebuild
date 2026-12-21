import glob
import pandas as pd

files = sorted(glob.glob("data/*.csv"))
print(len(files))

df = pd.read_csv(files[0])
print(df.head())
print(df["failure"].sum())
