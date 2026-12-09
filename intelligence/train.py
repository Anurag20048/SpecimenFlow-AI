"""Train and evaluate appointment workload models on simulated facilities."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, IsolationForest
from sklearn.metrics import average_precision_score, mean_absolute_error


def workload(seed=183, days=210):
    rng = np.random.default_rng(seed)
    timeline = []
    delay = []
    for day in range(days):
        weekday = day % 7
        for zone in range(3):
            demand = int(rng.poisson(10 + 3 * zone + (8 if weekday < 5 else 0)))
            timeline.append((day, weekday, zone, demand))
            for _ in range(demand):
                distance = rng.uniform(0, 22)
                booked = rng.integers(1, 12)
                hour = rng.integers(8, 18)
                late = max(0, .67 * distance + 1.8 * booked + 7 * (hour in (8, 17)) + rng.normal(0, 4))
                delay.append((day, distance, booked, hour, late))
    return np.asarray(timeline), np.asarray(delay)


def fit():
    demand, delay = workload()
    split = 168
    train_demand, test_demand = demand[demand[:, 0] < split], demand[demand[:, 0] >= split]
    train_delay, test_delay = delay[delay[:, 0] < split], delay[delay[:, 0] >= split]
    forecast = HistGradientBoostingRegressor(max_iter=100, random_state=13).fit(train_demand[:, 1:3], train_demand[:, -1])
    delay_model = HistGradientBoostingRegressor(max_iter=120, random_state=13).fit(train_delay[:, 1:4], train_delay[:, -1])
    rng = np.random.default_rng(42)
    telemetry_train = np.column_stack((rng.normal(50, 2.5, 1200), rng.normal(42, 4, 1200)))
    telemetry_test = np.vstack((np.column_stack((rng.normal(50, 2.5, 250), rng.normal(42, 4, 250))),
                                np.column_stack((rng.normal(78, 4, 50), rng.normal(63, 4, 50)))))
    detector = IsolationForest(random_state=5, contamination=.03).fit(telemetry_train)
    models = {"forecast": forecast, "delay": delay_model, "anomaly": detector}
    report = {
        "model": "synthetic-logistics-v1",
        "split": {"train_days": split, "test_days": 210 - split},
        "demand_mae": mean_absolute_error(test_demand[:, -1], forecast.predict(test_demand[:, 1:3])),
        "demand_flat_baseline_mae": mean_absolute_error(test_demand[:, -1], np.full(len(test_demand), train_demand[:, -1].mean())),
        "delay_mae": mean_absolute_error(test_delay[:, -1], delay_model.predict(test_delay[:, 1:4])),
        "delay_flat_baseline_mae": mean_absolute_error(test_delay[:, -1], np.full(len(test_delay), train_delay[:, -1].mean())),
        "anomaly_average_precision": average_precision_score([0] * 250 + [1] * 50, -detector.score_samples(telemetry_test)),
        "disclosure": "Metrics describe simulated data only. Predictions are separate from quality hold decisions.",
    }
    return models, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path("models.joblib"))
    parser.add_argument("--report", type=Path, default=Path("model-report.json"))
    args = parser.parse_args()
    models, report = fit()
    joblib.dump(models, args.model)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
