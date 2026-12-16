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


def safe_float(value):
    """Convert a CSV number to float, treating missing values as zero."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def calculate_player_rating(
    stats,
    attacking_peer_stats,
    defensive_peer_stats,
    rating_adjustment=0.0,
):
    """Calculate a player's weighted rating and each category's percentile."""
    attacking_weights = {
        "goal_contributions": 3 / 4,
        "goal_contributions_per_90": 1 / 4,
    }
    defensive_weights = {
        "conceded_per_90": 1,
        "cards_per_90": 1,
        "clean_sheets": 1,
        "clean_sheets_per_90": 1,
        "tackles_per_90": 1,
        "dispossessed_per_90": 1,
        "interceptions_per_90": 1,
        "shots_faced_per_90": 1,
        "dribbled_past_per_90": 1,
        "blocks_per_90": 1,
        "clearances_per_90": 1,
        "pen_committed_per_90": 1,
        "duels_won_per_90": 1,
    }
    position = stats["position"].casefold()
    is_defender = position == "defender"
    is_midfielder = position == "midfielder"
    defensive_metrics = set(defensive_weights)

    if is_defender:
        weights = {
            metric: weight * 0.10 for metric, weight in attacking_weights.items()
        }
        defensive_scale = 0.90 / sum(defensive_weights.values())
        weights.update(
            {
                metric: weight * defensive_scale
                for metric, weight in defensive_weights.items()
            }
        )
    elif is_midfielder:
        midfielder_category = stats["role"]
        attacking_share = {
            "Attacking": 0.75,
            "Central": 0.50,
            "Defensive": 0.25,
        }[midfielder_category]
        defensive_share = 1.0 - attacking_share
        weights = {
            metric: weight * attacking_share
            for metric, weight in attacking_weights.items()
        }
        defensive_scale = defensive_share / sum(defensive_weights.values())
        weights.update(
            {
                metric: weight * defensive_scale
                for metric, weight in defensive_weights.items()
            }
        )
    else:
        weights = attacking_weights.copy()

    lower_is_better = (
        {
            "conceded_per_90",
            "cards_per_90",
            "dispossessed_per_90",
            "shots_faced_per_90",
            "dribbled_past_per_90",
            "pen_committed_per_90",
        }
        if is_defender or is_midfielder
        else set()
    )

    category_scores = {}
    for metric in weights:
        metric_peers = (
            defensive_peer_stats
            if metric in defensive_metrics
            else attacking_peer_stats
        )
        score = percentile_score(
            stats[metric],
            [player_stats[metric] for player_stats in metric_peers],
        )
        category_scores[metric] = 100 - score if metric in lower_is_better else score

    rating = sum(
        category_scores[metric] * weight for metric, weight in weights.items()
    )
    return max(0.0, min(100.0, rating + rating_adjustment)), category_scores, weights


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
            calculate_player_rating(
                stats,
                all_player_stats,
                defender_stats,
                0.0,
            )[0],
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


def print_forward_rating_table(
    all_player_stats,
    defender_stats,
):
    """Print all forwards ordered from highest to lowest rating."""
    forward_stats = [
        stats
        for stats in all_player_stats
        if stats["position"].casefold() == "forward"
    ]
    rated_forwards = [
        (
            stats,
            calculate_player_rating(
                stats,
                forward_stats,
                defender_stats,
                0.0,
            )[0],
            stats["role"],
        )
        for stats in forward_stats
    ]
    rated_forwards.sort(key=lambda item: (-item[1], item[0]["name"].casefold()))

    name_width = max(
        len("Forward"), *(len(stats["name"]) for stats, _, _ in rated_forwards)
    )
    role_width = max(len("Role"), *(len(role) for _, _, role in rated_forwards))
    rank_width = len(str(len(rated_forwards)))
    print(
        f"{'Rank':>{rank_width}} | {'Forward':<{name_width}} | "
        f"{'Role':<{role_width}} | Rating"
    )
    print(
        f"{'-' * rank_width}-+-{'-' * name_width}-+-"
        f"{'-' * role_width}-+--------"
    )
    for rank, (stats, rating, role) in enumerate(rated_forwards, start=1):
        print(
            f"{rank:>{rank_width}} | {stats['name']:<{name_width}} | "
            f"{role:<{role_width}} | {rating:>5.1f}/100"
        )


def print_midfielder_rating_table(all_player_stats):
    """Print all midfielders ordered from highest to lowest rating."""
    midfielder_stats = [
        stats
        for stats in all_player_stats
        if stats["position"].casefold() == "midfielder"
    ]
    rated_midfielders = [
        (
            stats,
            calculate_player_rating(
                stats,
                midfielder_stats,
                midfielder_stats,
                0.0,
            )[0],
            stats["role"],
        )
        for stats in midfielder_stats
    ]
    rated_midfielders.sort(key=lambda item: (-item[1], item[0]["name"].casefold()))

    name_width = max(
        len("Midfielder"),
        *(len(stats["name"]) for stats, _, _ in rated_midfielders),
    )
    role_width = max(
        len("Category"),
        *(len(role) for _, _, role in rated_midfielders),
    )
    rank_width = len(str(len(rated_midfielders)))
    print(
        f"{'Rank':>{rank_width}} | {'Midfielder':<{name_width}} | "
        f"{'Category':<{role_width}} | Rating"
    )
    print(
        f"{'-' * rank_width}-+-{'-' * name_width}-+-"
        f"{'-' * role_width}-+--------"
    )
    for rank, (stats, rating, role) in enumerate(rated_midfielders, start=1):
        print(
            f"{rank:>{rank_width}} | {stats['name']:<{name_width}} | "
            f"{role:<{role_width}} | {rating:>5.1f}/100"
        )


def select_dataset():
    """Prompt the user to select a player stats CSV beside this script."""
    data_files = sorted(
        Path(__file__).parent.glob("*players*stats.csv"),
        key=lambda path: path.name.casefold(),
    )
    if not data_files:
        print("No player stats CSV datasets were found beside this script.")
        return None

    print("Available datasets:")
    for index, data_file in enumerate(data_files, start=1):
        print(f"{index}. {data_file.name}")

    while True:
        selection = input("Select a dataset number: ").strip()
        if selection.isdigit() and 1 <= int(selection) <= len(data_files):
            return data_files[int(selection) - 1]
        print(f"Enter a number from 1 to {len(data_files)}.")



def main():
    """Load player stats, calculate a weighted rating, and print the result."""
    csv_path = select_dataset()
    if csv_path is None:
        return

    min_appearances = (
        5 if "2026-to-2027" in csv_path.name else MIN_APPEARANCES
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
                "role": player["role"].strip(),
                "appearances": 0,
                "goals": 0,
                "assists": 0,
                "clean_sheets": 0,
                "minutes": 0.0,
                "goals_per_90_minutes": 0.0,
                "assists_per_90_minutes": 0.0,
                "conceded_per_90_minutes": 0.0,
                "cards_per_90_minutes": 0.0,
                "tackles_per_90_minutes": 0.0,
                "dispossessed_per_90_minutes": 0.0,
                "interceptions_per_90_minutes": 0.0,
                "shots_faced_per_90_minutes": 0.0,
                "dribbled_past_per_90_minutes": 0.0,
                "blocks_per_90_minutes": 0.0,
                "clearances_per_90_minutes": 0.0,
                "pen_committed_per_90_minutes": 0.0,
                "duels_won_per_90_minutes": 0.0,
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
            safe_float(player["conceded_per_90_overall"]) * minutes
        )
        stats["cards_per_90_minutes"] += (
            safe_float(player["cards_per_90_overall"]) * minutes
        )
        defensive_per_90_fields = {
            "tackles_per_90": "tackles_per_90_overall",
            "dispossessed_per_90": "dispossesed_per_90_overall",
            "interceptions_per_90": "interceptions_per_90_overall",
            "shots_faced_per_90": "shots_faced_per_90_overall",
            "dribbled_past_per_90": "dribbled_past_per_90_overall",
            "blocks_per_90": "blocks_per_90_overall",
            "clearances_per_90": "clearances_per_90_overall",
            "pen_committed_per_90": "pen_committed_per_90_overall",
            "duels_won_per_90": "duels_won_per_90_overall",
        }
        for stats_field, csv_field in defensive_per_90_fields.items():
            stats[f"{stats_field}_minutes"] += (
                safe_float(player[csv_field]) * minutes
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
        defensive_per_90_fields = (
            "tackles_per_90",
            "dispossessed_per_90",
            "interceptions_per_90",
            "shots_faced_per_90",
            "dribbled_past_per_90",
            "blocks_per_90",
            "clearances_per_90",
            "pen_committed_per_90",
            "duels_won_per_90",
        )
        for stats_field in defensive_per_90_fields:
            stats[stats_field] = (
                stats[f"{stats_field}_minutes"] / minutes
                if minutes
                else 0.0
            )
        stats["goal_contributions"] = stats["goals"] + stats["assists"]
        stats["goal_contributions_per_90"] = (
            stats["goals_per_90"] + stats["assists_per_90"]
        )

    all_player_stats = [
        stats
        for stats in stats_by_player.values()
        if stats["position"].casefold() != "goalkeeper"
        and stats["appearances"] >= min_appearances
    ]
    defender_stats = [
        stats
        for stats in all_player_stats
        if stats["position"].casefold() == "defender"
    ]
    forward_stats = [
        stats
        for stats in all_player_stats
        if stats["position"].casefold() == "forward"
    ]
    midfielder_stats = [
        stats
        for stats in all_player_stats
        if stats["position"].casefold() == "midfielder"
    ]
    player_name = input(
        "Enter a player name, or type 'defenders', 'midfielders', "
        "or 'forwards' for a rating table: "
    ).strip().casefold()
    if player_name == "defenders":
        print_defender_rating_table(all_player_stats)
        return
    if player_name == "forwards":
        print_forward_rating_table(
            all_player_stats,
            defender_stats,
        )
        return
    if player_name == "midfielders":
        print_midfielder_rating_table(all_player_stats)
        return

    # Stop if the entered name does not match a player in the dataset.
    if player_name not in stats_by_player:
        print("Player not found.")
        return

    stats = stats_by_player[player_name]
    if stats["position"].casefold() == "goalkeeper":
        print("Goalkeepers are excluded from the rating system.")
        return
    if stats["appearances"] < min_appearances:
        print(
            f"At least {min_appearances} appearances are required for a rating."
        )
        return

    position = stats["position"].casefold()
    is_defender = position == "defender"
    is_midfielder = position == "midfielder"
    attacking_peer_stats = (
        midfielder_stats
        if position == "midfielder"
        else forward_stats
        if position == "forward"
        else all_player_stats
    )
    defensive_peer_stats = (
        midfielder_stats if position == "midfielder" else defender_stats
    )
    rating, category_scores, weights = calculate_player_rating(
        stats,
        attacking_peer_stats,
        defensive_peer_stats,
        0.0,
    )

    print(f"Player: {stats['name']}")
    print(f"Appearances: {stats['appearances']}")
    print(f"Goals: {stats['goals']}")
    print(f"Assists: {stats['assists']}")
    print(f"Goals per 90: {stats['goals_per_90']:.2f}")
    print(f"Assists per 90: {stats['assists_per_90']:.2f}")
    if position == "midfielder":
        print(f"Midfielder category: {stats['role']}")
    if is_defender or is_midfielder:
        print(f"Goals conceded per 90: {stats['conceded_per_90']:.2f}")
        print(f"Cards per 90: {stats['cards_per_90']:.2f}")
        print(f"Clean sheets: {stats['clean_sheets']}")
        print(f"Clean sheets per 90: {stats['clean_sheets_per_90']:.2f}")
        print(f"Tackles per 90: {stats['tackles_per_90']:.2f}")
        print(f"Dispossessed per 90: {stats['dispossessed_per_90']:.2f}")
        print(f"Interceptions per 90: {stats['interceptions_per_90']:.2f}")
        print(f"Shots faced per 90: {stats['shots_faced_per_90']:.2f}")
        print(f"Dribbled past per 90: {stats['dribbled_past_per_90']:.2f}")
        print(f"Blocks per 90: {stats['blocks_per_90']:.2f}")
        print(f"Clearances per 90: {stats['clearances_per_90']:.2f}")
        print(f"Penalties committed per 90: {stats['pen_committed_per_90']:.2f}")
        print(f"Duels won per 90: {stats['duels_won_per_90']:.2f}")
    for metric, weight in weights.items():
        score = category_scores[metric]
        print(
            f"{metric.replace('_', ' ').title()} category score "
            f"({weight:.1%}): {score:.1f}/100"
        )
    print(f"Rating: {rating:.1f}/100")


if __name__ == "__main__":
    main()


