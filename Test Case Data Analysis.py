import csv
from pathlib import Path
#import soccerdata as sd
# Create scraper class instance
#fbref = sd.FBref()
#player_season_stats = fbref.read_player_season_stats(stat_type="standard")


def percentile_score(value, peer_values):
    if len(peer_values) <= 1:
        return 100.0

    below = sum(peer_value < value for peer_value in peer_values)
    tied = sum(peer_value == value for peer_value in peer_values)
    average_rank = below + (tied - 1) / 2
    return average_rank / (len(peer_values) - 1) * 100



def main():
    csv_path = Path(__file__).with_name(
        "england-premier-league-players-2018-to-2019-stats.csv"
    )

    with csv_path.open(newline="", encoding="utf-8-sig") as csv_file:
        players = list(csv.DictReader(csv_file))

    stats_by_player = {}
    for player in players:
        name = player["full_name"].strip()
        player_key = name.casefold()
        minutes = float(player["minutes_played_overall"])
        stats = stats_by_player.setdefault(
            player_key,
            {
                "name": name,
                "goals": 0,
                "assists": 0,
                "minutes": 0.0,
                "goals_per_90_minutes": 0.0,
                "assists_per_90_minutes": 0.0,
            },
        )
        stats["goals"] += int(player["goals_overall"])
        stats["assists"] += int(player["assists_overall"])
        stats["minutes"] += minutes
        stats["goals_per_90_minutes"] += (
            float(player["goals_per_90_overall"]) * minutes
        )
        stats["assists_per_90_minutes"] += (
            float(player["assists_per_90_overall"]) * minutes
        )

    for stats in stats_by_player.values():
        minutes = stats["minutes"]
        stats["goals_per_90"] = (
            stats["goals_per_90_minutes"] / minutes if minutes else 0.0
        )
        stats["assists_per_90"] = (
            stats["assists_per_90_minutes"] / minutes if minutes else 0.0
        )

    player_name = input("Enter a player name: ").strip().casefold()
    if player_name not in stats_by_player:
        print("Player not found.")
        return

    stats = stats_by_player[player_name]
    metrics = ("goals", "assists", "goals_per_90", "assists_per_90")
    category_scores = {
        metric: percentile_score(
            stats[metric], [player_stats[metric] for player_stats in stats_by_player.values()]
        )
        for metric in metrics
    }
    rating = sum(category_scores.values()) / len(metrics)

    print(f"Player: {stats['name']}")
    print(f"Goals: {stats['goals']}")
    print(f"Assists: {stats['assists']}")
    print(f"Goals per 90: {stats['goals_per_90']:.2f}")
    print(f"Assists per 90: {stats['assists_per_90']:.2f}")
    for metric, score in category_scores.items():
        print(f"{metric.replace('_', ' ').title()} category score (25%): {score:.1f}/100")
    print(f"Rating: {rating:.1f}/100")


if __name__ == "__main__":
    main()


