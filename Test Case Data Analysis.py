import pandas as pd  # pyright: ignore[reportMissingModuleSource]

csv_path = r"C:\Users\saket\Downloads\england-premier-league-players-2018-to-2019-stats.csv"
players = pd.read_csv(csv_path)

print(players.head())