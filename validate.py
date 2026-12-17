"""Artist-disjoint estimate and split-conformal residual band for the simulator."""

import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import mean_absolute_error, r2_score
from xgboost import XGBRegressor
from catboost import CatBoostRegressor
from lightgbm import LGBMRegressor
from features import load, design, DEFAULT


def metrics(y, p):
    return dict(mae=mean_absolute_error(y, p), r2=r2_score(y, p), rows=len(y))


def split(d):
    # Hold out lead artists. Remove any remaining shared collaborators.
    names = d.artist.str.lower().str.split(";")
    lead = names.str[0]
    i, j = next(
        GroupShuffleSplit(1, test_size=0.2, random_state=42).split(d, groups=lead)
    )
    excluded = set(names.iloc[j].explode())
    keep = names.iloc[i].map(lambda artists: excluded.isdisjoint(artists))
    return d.loc[keep[keep].index], d.iloc[j]


def run():
    d = load("Spotify_data.csv")
    pool, test = split(d)
    train, cal = split(pool)
    opts = dict(random_state=42, n_jobs=2, n_estimators=150, learning_rate=0.075)
    models = [
        XGBRegressor(**opts, max_depth=6),
        LGBMRegressor(**opts, verbosity=-1),
        CatBoostRegressor(
            iterations=150,
            depth=7,
            learning_rate=0.075,
            random_seed=42,
            thread_count=2,
            verbose=False,
            allow_writing_files=False,
        ),
    ]
    report = {"train": len(train), "calibration": len(cal), "models": {}}
    for m in models:
        m.fit(design(train, {}), train.popularity)
        report["models"][type(m).__name__] = metrics(
            test.popularity, m.predict(design(test, {}))
        )

    def forecast(t):
        return np.mean([m.predict(design(t, {})) for m in models], axis=0)

    q = float(np.quantile(abs(cal.popularity - forecast(cal)), 0.9, method="higher"))
    pred = forecast(test)
    report.update(
        ensemble=metrics(test.popularity, pred),
        radius=q,
        coverage=float(np.mean(abs(test.popularity - pred) <= q)),
    )
    report["genres"] = {
        g: metrics(test.popularity[mask], pred[mask])
        for g in sorted(test.track_genre.unique())
        if (mask := (test.track_genre == g)).sum() >= 30
    }
    models[0].save_model("starter/independent.json")
    models[1].booster_.save_model("starter/independent.txt")
    models[2].save_model("starter/independent.cbm")
    Path("starter/independent_report.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    run()
