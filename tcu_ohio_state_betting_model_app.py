import math
from dataclasses import dataclass

import streamlit as st
import pandas as pd

st.set_page_config(page_title="College Basketball Betting Model", layout="wide")


@dataclass
class TeamProfile:
    name: str
    points_per_game: float
    points_allowed: float
    fg_pct: float
    rebounds: float
    assists: float
    pace: float
    star_player: str
    notes: str


DEFAULT_TEAMS = {
    "TCU": TeamProfile(
        name="TCU",
        points_per_game=78.3,
        points_allowed=72.1,
        fg_pct=45.0,
        rebounds=36.2,
        assists=15.6,
        pace=70.0,
        star_player="David Punch",
        notes="Physical team with rebounding edge and reliable defense.",
    ),
    "Ohio State": TeamProfile(
        name="Ohio State",
        points_per_game=79.8,
        points_allowed=72.8,
        fg_pct=49.0,
        rebounds=33.2,
        assists=14.4,
        pace=70.0,
        star_player="Bruce Thornton",
        notes="More efficient offense with strong shot-making upside.",
    ),
}


def projected_points(team: TeamProfile, opp: TeamProfile) -> float:
    """Simple blended projection with small style-based adjustments."""
    base = (team.points_per_game + opp.points_allowed) / 2

    shooting_edge = (team.fg_pct - opp.fg_pct) * 0.15
    rebounding_edge = (team.rebounds - opp.rebounds) * 0.35
    playmaking_edge = (team.assists - opp.assists) * 0.20
    pace_adjustment = (team.pace + opp.pace - 140.0) * 0.25

    return round(base + shooting_edge + rebounding_edge + playmaking_edge + pace_adjustment, 1)



def confidence_score(spread_edge: float, total_edge: float, rebounding_gap: float, fg_gap: float) -> int:
    raw = (
        min(abs(spread_edge) * 9, 28)
        + min(abs(total_edge) * 3, 24)
        + min(abs(rebounding_gap) * 2.5, 24)
        + min(abs(fg_gap) * 2, 24)
    )
    return max(1, min(99, int(round(raw))))



def cover_probability(spread_edge: float) -> float:
    """Loose mapping from edge to probability, centered around 50%."""
    p = 0.50 + (spread_edge * 0.045)
    return max(0.05, min(0.95, p))



def american_to_decimal(odds: int) -> float:
    if odds > 0:
        return 1 + (odds / 100)
    return 1 + (100 / abs(odds))



def implied_probability_from_american(odds: int) -> float:
    if odds > 0:
        return 100 / (odds + 100)
    return abs(odds) / (abs(odds) + 100)



def expected_value(prob: float, odds: int, stake: float = 100.0) -> float:
    dec = american_to_decimal(odds)
    profit_if_win = stake * (dec - 1)
    loss_if_lose = stake
    return (prob * profit_if_win) - ((1 - prob) * loss_if_lose)


st.title("🏀 College Basketball Betting Model")
st.caption("Quick matchup model for spread, total, and lean analysis. Built for fast what-if testing.")

with st.sidebar:
    st.header("Game Setup")
    team_a_name = st.selectbox("Team A", options=list(DEFAULT_TEAMS.keys()), index=0)
    team_b_name = st.selectbox("Team B", options=[t for t in DEFAULT_TEAMS.keys() if t != team_a_name], index=0)

    st.subheader("Market Inputs")
    favorite_name = st.selectbox("Favorite", options=[team_a_name, team_b_name], index=1 if team_b_name == "Ohio State" else 0)
    market_spread = st.number_input("Spread (favorite negative)", value=-2.5, step=0.5)
    market_total = st.number_input("Over/Under", value=150.0, step=0.5)
    favorite_moneyline = st.number_input("Favorite Moneyline", value=-135, step=5)
    dog_moneyline = st.number_input("Underdog Moneyline", value=115, step=5)

    st.subheader("Model Weights")
    custom_rebound_weight = st.slider("Rebounding impact", min_value=0.0, max_value=1.0, value=0.35, step=0.05)
    custom_assist_weight = st.slider("Assist/playmaking impact", min_value=0.0, max_value=1.0, value=0.20, step=0.05)
    custom_fg_weight = st.slider("Shooting impact", min_value=0.0, max_value=0.5, value=0.15, step=0.05)


team_a = DEFAULT_TEAMS[team_a_name]
team_b = DEFAULT_TEAMS[team_b_name]

# apply custom weights inline for flexibility

def projected_points_custom(team: TeamProfile, opp: TeamProfile) -> float:
    base = (team.points_per_game + opp.points_allowed) / 2
    shooting_edge = (team.fg_pct - opp.fg_pct) * custom_fg_weight
    rebounding_edge = (team.rebounds - opp.rebounds) * custom_rebound_weight
    playmaking_edge = (team.assists - opp.assists) * custom_assist_weight
    pace_adjustment = (team.pace + opp.pace - 140.0) * 0.25
    return round(base + shooting_edge + rebounding_edge + playmaking_edge + pace_adjustment, 1)


team_a_proj = projected_points_custom(team_a, team_b)
team_b_proj = projected_points_custom(team_b, team_a)
projected_total = round(team_a_proj + team_b_proj, 1)
projected_margin = round(team_a_proj - team_b_proj, 1)

favorite_proj_margin = projected_margin if favorite_name == team_a.name else -projected_margin
spread_edge = round(favorite_proj_margin - abs(market_spread), 1)
total_edge = round(projected_total - market_total, 1)

team_a_cover_prob = cover_probability(projected_margin + market_spread if favorite_name == team_b.name else projected_margin - abs(market_spread))
team_b_cover_prob = cover_probability(-projected_margin + market_spread if favorite_name == team_a.name else -projected_margin - abs(market_spread))
over_prob = cover_probability(total_edge)
under_prob = 1 - over_prob

favorite_prob = team_a_cover_prob if favorite_name == team_a.name else team_b_cover_prob
underdog_prob = 1 - favorite_prob

favorite_ev = expected_value(favorite_prob, int(favorite_moneyline))
dog_ev = expected_value(underdog_prob, int(dog_moneyline))

rebounding_gap = round(team_a.rebounds - team_b.rebounds, 1)
fg_gap = round(team_a.fg_pct - team_b.fg_pct, 1)
confidence = confidence_score(spread_edge, total_edge, rebounding_gap, fg_gap)

winner = team_a.name if team_a_proj > team_b_proj else team_b.name if team_b_proj > team_a_proj else "Toss-up"
spread_pick = None
if favorite_name == team_a.name:
    spread_pick = team_b.name if projected_margin < abs(market_spread) else favorite_name
else:
    spread_pick = team_a.name if -projected_margin < abs(market_spread) else favorite_name

total_pick = "Over" if projected_total > market_total else "Under"

col1, col2, col3, col4 = st.columns(4)
col1.metric("Projected Winner", winner)
col2.metric("Projected Score", f"{team_a.name} {team_a_proj} - {team_b.name} {team_b_proj}")
col3.metric("Projected Total", projected_total, delta=round(projected_total - market_total, 1))
col4.metric("Confidence", f"{confidence}/99")

st.divider()

left, right = st.columns(2)
with left:
    st.subheader(f"{team_a.name} Profile")
    st.write(f"**Star player:** {team_a.star_player}")
    st.write(team_a.notes)
    st.dataframe(
        pd.DataFrame(
            {
                "Metric": ["Points/Game", "Points Allowed", "FG%", "Rebounds", "Assists", "Pace"],
                team_a.name: [
                    team_a.points_per_game,
                    team_a.points_allowed,
                    team_a.fg_pct,
                    team_a.rebounds,
                    team_a.assists,
                    team_a.pace,
                ],
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

with right:
    st.subheader(f"{team_b.name} Profile")
    st.write(f"**Star player:** {team_b.star_player}")
    st.write(team_b.notes)
    st.dataframe(
        pd.DataFrame(
            {
                "Metric": ["Points/Game", "Points Allowed", "FG%", "Rebounds", "Assists", "Pace"],
                team_b.name: [
                    team_b.points_per_game,
                    team_b.points_allowed,
                    team_b.fg_pct,
                    team_b.rebounds,
                    team_b.assists,
                    team_b.pace,
                ],
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

st.divider()

c1, c2 = st.columns(2)
with c1:
    st.subheader("Spread Analysis")
    st.write(f"**Market spread:** {favorite_name} {market_spread}")
    st.write(f"**Model margin ({team_a.name} - {team_b.name}):** {projected_margin}")
    st.write(f"**Spread pick:** {spread_pick}")
    st.write(f"**Edge vs market:** {spread_edge}")

    spread_table = pd.DataFrame(
        {
            "Side": [team_a.name, team_b.name],
            "Estimated Cover %": [round(team_a_cover_prob * 100, 1), round(team_b_cover_prob * 100, 1)],
        }
    )
    st.dataframe(spread_table, use_container_width=True, hide_index=True)

with c2:
    st.subheader("Total Analysis")
    st.write(f"**Market total:** {market_total}")
    st.write(f"**Model total:** {projected_total}")
    st.write(f"**Total pick:** {total_pick}")
    st.write(f"**Total edge:** {total_edge}")

    totals_table = pd.DataFrame(
        {
            "Bet": ["Over", "Under"],
            "Estimated Win %": [round(over_prob * 100, 1), round(under_prob * 100, 1)],
        }
    )
    st.dataframe(totals_table, use_container_width=True, hide_index=True)

st.divider()

m1, m2 = st.columns(2)
with m1:
    st.subheader("Moneyline Value")
    fav_implied = implied_probability_from_american(int(favorite_moneyline))
    dog_implied = implied_probability_from_american(int(dog_moneyline))
    ml_df = pd.DataFrame(
        {
            "Side": [favorite_name, team_b.name if favorite_name == team_a.name else team_a.name],
            "Odds": [int(favorite_moneyline), int(dog_moneyline)],
            "Implied %": [round(fav_implied * 100, 1), round(dog_implied * 100, 1)],
            "Model %": [round(favorite_prob * 100, 1), round(underdog_prob * 100, 1)],
            "EV per $100": [round(favorite_ev, 2), round(dog_ev, 2)],
        }
    )
    st.dataframe(ml_df, use_container_width=True, hide_index=True)

with m2:
    st.subheader("Matchup Notes")
    stronger_rebounding = team_a.name if team_a.rebounds > team_b.rebounds else team_b.name
    stronger_shooting = team_a.name if team_a.fg_pct > team_b.fg_pct else team_b.name
    lower_defense = team_a.name if team_a.points_allowed < team_b.points_allowed else team_b.name

    st.write(f"**Rebounding edge:** {stronger_rebounding}")
    st.write(f"**Shooting edge:** {stronger_shooting}")
    st.write(f"**Better scoring defense:** {lower_defense}")

    if total_pick == "Over":
        st.info("Model expects enough pace and efficiency to beat the posted total.")
    else:
        st.info("Model expects defense or slower possessions to keep the game under.")

    if spread_pick == stronger_rebounding:
        st.success("Spread lean aligns with the rebounding profile, which can matter in tournament-style games.")
    else:
        st.warning("Spread lean is more dependent on shot-making than physical control.")

st.divider()

st.subheader("Editable Team Inputs")
editor_df = pd.DataFrame(
    [
        {
            "Team": team_a.name,
            "Points/Game": team_a.points_per_game,
            "Points Allowed": team_a.points_allowed,
            "FG%": team_a.fg_pct,
            "Rebounds": team_a.rebounds,
            "Assists": team_a.assists,
            "Pace": team_a.pace,
        },
        {
            "Team": team_b.name,
            "Points/Game": team_b.points_per_game,
            "Points Allowed": team_b.points_allowed,
            "FG%": team_b.fg_pct,
            "Rebounds": team_b.rebounds,
            "Assists": team_b.assists,
            "Pace": team_b.pace,
        },
    ]
)

st.data_editor(editor_df, use_container_width=True, hide_index=True, disabled=["Team"])

st.markdown("---")
st.caption("For educational use only. This is a lightweight handicapping model, not betting advice.")
st.caption("Red Griffon Analytics")
