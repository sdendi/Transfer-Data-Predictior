import csv
from pathlib import Path
#import soccerdata as sd
# Create scraper class instance
#fbref = sd.FBref()
#player_season_stats = fbref.read_player_season_stats(stat_type="standard")

MIN_APPEARANCES = 15


def percentile_score(value, peer_values):
    """Return a value's percentile among peers, averaging the rank of ties."""
    if len(peer_values) <= 1:
        return 100.0

    below = sum(peer_value < value for peer_value in peer_values)
    tied = sum(peer_value == value for peer_value in peer_values)
    average_rank = below + (tied - 1) / 2
    return average_rank / (len(peer_values) - 1) * 100


def calculate_player_rating(stats, all_player_stats, defender_stats):
    """Calculate a player's weighted rating and each category's percentile."""
    attacking_weights = {
        "goals": 0.025,
        "assists": 0.025,
        "goals_per_90": 0.025,
        "assists_per_90": 0.025,
    }
    is_defender = stats["position"].casefold() == "defender"
    weights = (
        attacking_weights.copy()
        if is_defender
        else {metric: 0.25 for metric in attacking_weights}
    )
    defensive_metrics = {
        "conceded_per_90",
        "cards_per_90",
        "clean_sheets",
        "clean_sheets_per_90",
    }
    lower_is_better = set()

    if is_defender:
        weights.update(
            {
                "conceded_per_90": 0.40,
                "cards_per_90": 0.10,
                "clean_sheets": 0.20,
                "clean_sheets_per_90": 0.20,
            }
        )
        lower_is_better = {"conceded_per_90", "cards_per_90"}

    category_scores = {}
    for metric in weights:
        metric_peers = (
            defender_stats if metric in defensive_metrics else all_player_stats
        )
        score = percentile_score(
            stats[metric],
            [player_stats[metric] for player_stats in metric_peers],
        )
        category_scores[metric] = 100 - score if metric in lower_is_better else score

    rating = sum(
        category_scores[metric] * weight for metric, weight in weights.items()
    )
    return rating, category_scores, weights


def print_defender_rating_table(all_player_stats):
    """Print all defenders ordered from highest to lowest rating."""
    defender_stats = [
        stats
        for stats in all_player_stats
        if stats["position"].casefold() == "defender"
    ]
    rated_defenders = [
        (
            stats,
            calculate_player_rating(stats, all_player_stats, defender_stats)[0],
        )
        for stats in defender_stats
    ]
    rated_defenders.sort(key=lambda item: (-item[1], item[0]["name"].casefold()))

    name_width = max(len("Defender"), *(len(stats["name"]) for stats, _ in rated_defenders))
    rank_width = len(str(len(rated_defenders)))
    print(f"{'Rank':>{rank_width}} | {'Defender':<{name_width}} | Rating")
    print(f"{'-' * rank_width}-+-{'-' * name_width}-+--------")
    for rank, (stats, rating) in enumerate(rated_defenders, start=1):
        print(
            f"{rank:>{rank_width}} | {stats['name']:<{name_width}} | "
            f"{rating:>5.1f}/100"
        )



def main():
    """Load player stats, calculate a weighted rating, and print the result."""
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
                "position": player["position"].strip(),
                "appearances": 0,
                "goals": 0,
                "assists": 0,
                "clean_sheets": 0,
                "minutes": 0.0,
                "goals_per_90_minutes": 0.0,
                "assists_per_90_minutes": 0.0,
                "conceded_per_90_minutes": 0.0,
                "cards_per_90_minutes": 0.0,
            },
        )
        stats["appearances"] += int(player["appearances_overall"])
        stats["goals"] += int(player["goals_overall"])
        stats["assists"] += int(player["assists_overall"])
        stats["clean_sheets"] += int(player["clean_sheets_overall"])
        stats["minutes"] += minutes
        stats["goals_per_90_minutes"] += (
            float(player["goals_per_90_overall"]) * minutes
        )
        stats["assists_per_90_minutes"] += (
            float(player["assists_per_90_overall"]) * minutes
        )
        stats["conceded_per_90_minutes"] += (
            float(player["conceded_per_90_overall"]) * minutes
        )
        stats["cards_per_90_minutes"] += (
            float(player["cards_per_90_overall"]) * minutes
        )

    for stats in stats_by_player.values():
        minutes = stats["minutes"]
        stats["goals_per_90"] = (
            stats["goals_per_90_minutes"] / minutes if minutes else 0.0
        )
        stats["assists_per_90"] = (
            stats["assists_per_90_minutes"] / minutes if minutes else 0.0
        )
        stats["conceded_per_90"] = (
            stats["conceded_per_90_minutes"] / minutes if minutes else 0.0
        )
        stats["cards_per_90"] = (
            stats["cards_per_90_minutes"] / minutes if minutes else 0.0
        )
        stats["clean_sheets_per_90"] = (
            stats["clean_sheets"] * 90 / minutes if minutes else 0.0
        )

    all_player_stats = [
        stats
        for stats in stats_by_player.values()
        if stats["position"].casefold() != "goalkeeper"
        and stats["appearances"] >= MIN_APPEARANCES
    ]
    defender_stats = [
        stats
        for stats in all_player_stats
        if stats["position"].casefold() == "defender"
    ]
    player_name = input(
        "Enter a player name, or type 'defenders' for the rating table: "
    ).strip().casefold()
    if player_name == "defenders":
        print_defender_rating_table(all_player_stats)
        return

    # Stop if the entered name does not match a player in the dataset.
    if player_name not in stats_by_player:
        print("Player not found.")
        return

    stats = stats_by_player[player_name]
    if stats["position"].casefold() == "goalkeeper":
        print("Goalkeepers are excluded from the rating system.")
        return
    if stats["appearances"] < MIN_APPEARANCES:
        print(
            f"At least {MIN_APPEARANCES} appearances are required for a rating."
        )
        return

    is_defender = stats["position"].casefold() == "defender"
    rating, category_scores, weights = calculate_player_rating(
        stats, all_player_stats, defender_stats
    )

    print(f"Player: {stats['name']}")
    print(f"Appearances: {stats['appearances']}")
    print(f"Goals: {stats['goals']}")
    print(f"Assists: {stats['assists']}")
    print(f"Goals per 90: {stats['goals_per_90']:.2f}")
    print(f"Assists per 90: {stats['assists_per_90']:.2f}")
    if is_defender:
        print(f"Goals conceded per 90: {stats['conceded_per_90']:.2f}")
        print(f"Cards per 90: {stats['cards_per_90']:.2f}")
        print(f"Clean sheets: {stats['clean_sheets']}")
        print(f"Clean sheets per 90: {stats['clean_sheets_per_90']:.2f}")
    for metric, weight in weights.items():
        score = category_scores[metric]
        print(
            f"{metric.replace('_', ' ').title()} category score "
            f"({weight:.1%}): {score:.1f}/100"
        )
    print(f"Rating: {rating:.1f}/100")


if __name__ == "__main__":
    main()


