import json
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_squared_error

from src.data_types import Draft
from src.path import ADP_CSV_PATH, DRAFTS_METADATA_PATH


class HistoricalResult(NamedTuple):
    fantasy_points: float
    expected_diff: float
    adp: float


def main():
    # urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    train_model()


def train_table() -> list[dict[str, Any]]:
    with DRAFTS_METADATA_PATH.open(encoding="utf-8") as f:
        drafts: list[Draft] = json.load(f)
    rows: list[dict[str, Any]] = []
    merged = pd.read_csv(ADP_CSV_PATH, dtype={"player_id": "string"})
    historical_results = pd.read_csv(
        ADP_CSV_PATH.with_name("merged.csv"),
        dtype={"player_id": "string"},
    )
    history_records = {
        (int(result_year), str(result_player_id)): HistoricalResult(
            fantasy_points=float(fantasy_points),
            expected_diff=float(expected_diff),
            adp=float(adp),
        )
        for (
            result_year,
            result_player_id,
            fantasy_points,
            expected_diff,
            adp,
        ) in historical_results[
            ["year", "player_id", "fantasyPts", "expected_diff", "AVG"]
        ].itertuples(index=False, name=None)
        if pd.notna(result_player_id)
    }
    history_years: dict[str, list[int]] = {}
    for result_year, result_player_id in history_records:
        history_years.setdefault(result_player_id, []).append(result_year)
    pos_to_num = {
        "QB": 0,
        "RB": 1,
        "WR": 2,
        "TE": 3,
    }
    for draft in drafts:
        team_pos_count = np.zeros((4, draft["teams"]))
        merged_year = merged.loc[merged["year"] == int(draft["season"])]
        merged_year = merged_year.sort_values("AVG")
        qb_list = merged_year.loc[merged_year["position"] == "QB"]
        qb_list = qb_list.set_index("player_id")["AVG"].to_dict()
        rb_list = merged_year.loc[merged_year["position"] == "RB"]
        rb_list = rb_list.set_index("player_id")["AVG"].to_dict()
        wr_list = merged_year.loc[merged_year["position"] == "WR"]
        wr_list = wr_list.set_index("player_id")["AVG"].to_dict()
        te_list = merged_year.loc[merged_year["position"] == "TE"]
        te_list = te_list.set_index("player_id")["AVG"].to_dict()
        position_lists = {"QB": qb_list, "WR": wr_list, "RB": rb_list, "TE": te_list}
        # create a deque of qbs and pop each time one is taken
        for pick in draft["picks"]:
            row: dict[str, Any] = dict(pick)
            # historical features between here

            season = int(draft["season"])
            player_id = str(pick["player_id"])
            prior_year = history_records.get((season - 1, player_id))
            two_year_history = [
                history_records[(history_year, player_id)]
                for history_year in (season - 2, season - 1)
                if (history_year, player_id) in history_records
            ]
            two_year_points = [
                result.fantasy_points
                for result in two_year_history
                if pd.notna(result.fantasy_points)
            ]
            two_year_expected_diffs = [
                result.expected_diff
                for result in two_year_history
                if pd.notna(result.expected_diff)
            ]

            row["prior_year_fantasy_points"] = (
                prior_year.fantasy_points
                if prior_year is not None and pd.notna(prior_year.fantasy_points)
                else 0.0
            )
            row["prior_year_expected_diff"] = (
                prior_year.expected_diff
                if prior_year is not None and pd.notna(prior_year.expected_diff)
                else 0.0
            )
            row["prior_year_adp"] = (
                prior_year.adp
                if prior_year is not None and pd.notna(prior_year.adp)
                else 0.0
            )
            row["two_year_fantasy_points_mean"] = (
                float(np.mean(two_year_points)) if two_year_points else 0.0
            )
            row["two_year_expected_diff_mean"] = (
                float(np.mean(two_year_expected_diffs))
                if two_year_expected_diffs
                else 0.0
            )
            row["history_season_count"] = float(
                sum(
                    history_year < season
                    for history_year in history_years.get(player_id, [])
                )
            )
            row["prior_year_missing"] = float(prior_year is None)

            # historical features between here

            row["team_count"] = draft["teams"]
            row["season"] = int(draft["season"])
            row["is_qb"] = 1 if pick["player_position"] == "QB" else 0
            row["is_rb"] = 1 if pick["player_position"] == "RB" else 0
            row["is_wr"] = 1 if pick["player_position"] == "WR" else 0
            row["is_te"] = 1 if pick["player_position"] == "TE" else 0
            if pick["player_id"] in position_lists[pick["player_position"]]:
                del position_lists[pick["player_position"]][pick["player_id"]]
            row["my_qb_picked"] = int(team_pos_count[0][pick["roster_id"] - 1])
            row["my_rb_picked"] = int(team_pos_count[1][pick["roster_id"] - 1])
            row["my_wr_picked"] = int(team_pos_count[2][pick["roster_id"] - 1])
            row["my_te_picked"] = int(team_pos_count[3][pick["roster_id"] - 1])
            row["total_qb_picked"] = int(sum(team_pos_count[0]))
            row["total_rb_picked"] = int(sum(team_pos_count[1]))
            row["total_wr_picked"] = int(sum(team_pos_count[2]))
            row["total_te_picked"] = int(sum(team_pos_count[3]))

            row["next_best_qb"] = list(qb_list.values())[0]
            row["next_best_rb"] = list(rb_list.values())[0]
            row["next_best_wr"] = list(wr_list.values())[0]
            row["next_best_te"] = list(te_list.values())[0]
            row["second_best_qb"] = list(qb_list.values())[1]
            row["second_best_rb"] = list(rb_list.values())[1]
            row["second_best_wr"] = list(wr_list.values())[1]
            row["second_best_te"] = list(te_list.values())[1]
            row["wr_per_team"] = sum(team_pos_count[2]) / draft["teams"]
            row["wr_picked_normalized"] = (
                0
                if row["pick_no"] <= 1
                else sum(team_pos_count[2]) / (row["pick_no"] - 1)
            )
            row["rb_per_team"] = sum(team_pos_count[1]) / draft["teams"]
            row["rb_picked_normalized"] = (
                0
                if row["pick_no"] <= 1
                else sum(team_pos_count[1]) / (row["pick_no"] - 1)
            )
            row["qb_per_team"] = sum(team_pos_count[0]) / draft["teams"]
            row["qb_picked_normalized"] = (
                0
                if row["pick_no"] <= 1
                else sum(team_pos_count[0]) / (row["pick_no"] - 1)
            )
            row["te_per_team"] = sum(team_pos_count[3]) / draft["teams"]
            row["te_picked_normalized"] = (
                0
                if row["pick_no"] <= 1
                else sum(team_pos_count[3]) / (row["pick_no"] - 1)
            )

            row["target_score"] = draft["team_player_impact"][pick["roster_id"] - 1]
            row["weekly_z"] = draft["total_weekly_z"][pick["roster_id"] - 1]
            row["start_ratio"] = draft["total_start_ratio"][pick["roster_id"] - 1]
            row["mean_drafted_starter_points_z"] = draft[
                "mean_drafted_starter_points_z"
            ][pick["roster_id"] - 1]
            if pd.isna(row["mean_drafted_starter_points_z"]):
                print(draft)
                continue
            team_pos_count[pos_to_num[pick["player_position"]]][
                pick["roster_id"] - 1
            ] += 1
            if pick["adp"]:
                row["pos_gap"] = (
                    row[f"next_best_{pick['player_position'].lower()}"] - pick["adp"]
                )
                rows.append(row)
    return rows


def train_model():
    df = pd.DataFrame(train_table())
    train = df[df["season"] < 2025]
    test = df[df["season"] >= 2025]
    X_train = train[
        "pick_no, round, draft_slot, adp, overall_rank, pos_rank, team_count, is_qb, is_rb, is_wr, is_te, my_qb_picked, my_rb_picked, my_wr_picked, my_te_picked, total_qb_picked, total_rb_picked, total_wr_picked, total_te_picked, next_best_qb, next_best_rb, next_best_wr, next_best_te, second_best_qb, second_best_rb, second_best_wr, second_best_te, pos_gap, wr_per_team, wr_picked_normalized, rb_per_team, rb_picked_normalized, qb_per_team, qb_picked_normalized, te_per_team, te_picked_normalized, candidate_value_over_cost, starter_adp_mean, roster_value_over_cost_sum, starter_adp_mean_league_z, roster_value_over_cost_sum_league_z, pick_progress".split(
            ", "
        )
    ]
    y_train = train["mean_drafted_starter_points_z"]
    X_test = test[
        "pick_no, round, draft_slot, adp, overall_rank, pos_rank, team_count, is_qb, is_rb, is_wr, is_te, my_qb_picked, my_rb_picked, my_wr_picked, my_te_picked, total_qb_picked, total_rb_picked, total_wr_picked, total_te_picked, next_best_qb, next_best_rb, next_best_wr, next_best_te, second_best_qb, second_best_rb, second_best_wr, second_best_te, pos_gap, wr_per_team, wr_picked_normalized, rb_per_team, rb_picked_normalized, qb_per_team, qb_picked_normalized, te_per_team, te_picked_normalized, candidate_value_over_cost, starter_adp_mean, roster_value_over_cost_sum, starter_adp_mean_league_z, roster_value_over_cost_sum_league_z, pick_progress".split(
            ", "
        )
    ]
    y_test = test["mean_drafted_starter_points_z"]
    model = Ridge(alpha=10_000.0).fit(X_train, y_train)
    estimate = model.predict(X_test)

    print(mean_squared_error(y_test, estimate))


if __name__ == "__main__":
    main()
