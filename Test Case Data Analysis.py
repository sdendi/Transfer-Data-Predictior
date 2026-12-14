import csv
import unicodedata
from pathlib import Path
#import soccerdata as sd
# Create scraper class instance
#fbref = sd.FBref()
#player_season_stats = fbref.read_player_season_stats(stat_type="standard")

MIN_APPEARANCES = 15

# Main positions from Transfermarkt's 2018/19 squad pages.
FORWARD_ROLE_NAMES = {
    "Winger": """
        adamatraore ademolalookman alirezajahanbakhsh androstownsend
        christianatsutwasam davidbrooks davidjuniorhoilett demaraigray
        diogojota dwightmcneil edenhazard eriklamela felipeanderson
        floydayite gradydiangana harveybarnes helderwandersousaazevedocosta
        heungminson isaacmbenza ivancavaleiro johannberggumundsson jordonibe
        joseizquierdo joshmurphy juniorstanislas leroysane lucasmoura
        marcusrashford mohamedsalah nathanredmond nathanielmendezlaing
        pedrorodriguez rachidghezzal raheemsterling riyadmahrez robertsnodgrass
        robertkenedynunesdonascimento ryanfraser ryangunobabel sadiomane
        sollymarch theowalcott wilfriedzaha willian bernardaniciocaldeiraduarte
        alexiwobi
    """,
    "Striker": """
        aleksandarmitrovic alexandrelacazette alexissanchez alvaromorata
        andregray anthonymartial ashleybarnes ayozeperez callumpaterson
        callumwilson cenktosun charlieaustin chriswood christianbenteke
        danielsturridge dannyings dominiccalvertlewin eliaskachunga
        fernandollorentetorres florinandone gabrieljesus gerarddeulofeu
        glennmurray harrykane isaacsuccess jamievardy javierhernandez
        jordanayew joselu joshuaking         kelechiiheanacho kennethdahrupzohore
        laurentdepoitre lucasperez lucianovietto lysmousset markoarnautovic
        michailantonio mohamedelyounoussi oliviergiroud oumarniasse
        pierreemerickaubameyang rauljimenez richarlison romelulukaku rondon
        samvokes sergioaguero shinjiokazaki stevemounie troydeeney robertofirmino
        yoshinorimuto jurgenlocadia
    """,
    "Other/Unverified": """
         
    """,
}
FORWARD_ROLE_BY_NAME = {
    player_name: role
    for role, player_names in FORWARD_ROLE_NAMES.items()
    for player_name in player_names.split()
}


def percentile_score(value, peer_values):
    """Return a value's percentile among peers, averaging the rank of ties."""
    if len(peer_values) <= 1:
        return 100.0

    below = sum(peer_value < value for peer_value in peer_values)
    tied = sum(peer_value == value for peer_value in peer_values)
    average_rank = below + (tied - 1) / 2
    return average_rank / (len(peer_values) - 1) * 100


def forward_role(name):
    """Return a sourced role designation, or an explicit fallback."""
    normalized_name = "".join(
        character
        for character in unicodedata.normalize("NFKD", name)
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
        if character.isalnum()
    )
    return FORWARD_ROLE_BY_NAME.get(normalized_name, "Other/Unverified")


def calculate_player_rating(stats, attacking_peer_stats, defensive_peer_stats):
    """Calculate a player's weighted rating and each category's percentile."""
    attacking_weights = {
        "goal_contributions": 3 / 4,
        "goal_contributions_per_90": 1 / 4,
    }
    defensive_weights = {
        "conceded_per_90": 0.40,
        "cards_per_90": 0.10,
        "clean_sheets": 0.20,
        "clean_sheets_per_90": 0.20,
    }
    position = stats["position"].casefold()
    is_defender = position == "defender"
    is_midfielder = position == "midfielder"
    defensive_metrics = set(defensive_weights)

    if is_defender:
        weights = {
            metric: weight * 0.10 for metric, weight in attacking_weights.items()
        }
        weights.update(defensive_weights)
    elif is_midfielder:
        weights = {
            metric: weight * 0.50 for metric, weight in attacking_weights.items()
        }
        defensive_scale = 0.50 / sum(defensive_weights.values())
        weights.update(
            {
                metric: weight * defensive_scale
                for metric, weight in defensive_weights.items()
            }
        )
    else:
        weights = attacking_weights.copy()

    lower_is_better = (
        {"conceded_per_90", "cards_per_90"}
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


def print_forward_rating_table(all_player_stats, defender_stats):
    """Print all forwards ordered from highest to lowest rating."""
    forward_stats = [
        stats
        for stats in all_player_stats
        if stats["position"].casefold() == "forward"
    ]
    rated_forwards = [
        (
            stats,
            calculate_player_rating(stats, forward_stats, defender_stats)[0],
            forward_role(stats["name"]),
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
            calculate_player_rating(stats, midfielder_stats, midfielder_stats)[0],
        )
        for stats in midfielder_stats
    ]
    rated_midfielders.sort(key=lambda item: (-item[1], item[0]["name"].casefold()))

    name_width = max(
        len("Midfielder"), *(len(stats["name"]) for stats, _ in rated_midfielders)
    )
    rank_width = len(str(len(rated_midfielders)))
    print(f"{'Rank':>{rank_width}} | {'Midfielder':<{name_width}} | Rating")
    print(f"{'-' * rank_width}-+-{'-' * name_width}-+--------")
    for rank, (stats, rating) in enumerate(rated_midfielders, start=1):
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
        stats["goal_contributions"] = stats["goals"] + stats["assists"]
        stats["goal_contributions_per_90"] = (
            stats["goals_per_90"] + stats["assists_per_90"]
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
        print_forward_rating_table(all_player_stats, defender_stats)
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
    if stats["appearances"] < MIN_APPEARANCES:
        print(
            f"At least {MIN_APPEARANCES} appearances are required for a rating."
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
        stats, attacking_peer_stats, defensive_peer_stats
    )

    print(f"Player: {stats['name']}")
    print(f"Appearances: {stats['appearances']}")
    print(f"Goals: {stats['goals']}")
    print(f"Assists: {stats['assists']}")
    print(f"Goals per 90: {stats['goals_per_90']:.2f}")
    print(f"Assists per 90: {stats['assists_per_90']:.2f}")
    if is_defender or is_midfielder:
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


