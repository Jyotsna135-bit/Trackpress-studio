"""Optional genre input, with the same artist-disjoint benchmark as validate.py."""

from pathlib import Path
import json
import numpy as np
from catboost import CatBoostRegressor
from validate import metrics, split
from features import load, design


def inputs(frame):
    x = design(frame, {})
    x["track_genre"] = frame.track_genre
    return x


def train():
    data = load("Spotify_data.csv")
    pool, test = split(data)
    train, cal = split(pool)
    model = CatBoostRegressor(
        iterations=240,
        depth=7,
        learning_rate=0.08,
        random_seed=42,
        verbose=False,
        thread_count=2,
        allow_writing_files=False,
    )
    model.fit(inputs(train), train.popularity, cat_features=["track_genre"])
    prediction = model.predict(inputs(test))
    residual = abs(cal.popularity - model.predict(inputs(cal)))
    report = metrics(test.popularity, prediction)
    report["genres"] = {}
    q = float(np.quantile(residual, 0.9, method="higher"))
    for g in sorted(train.track_genre.unique()):
        m = test.track_genre == g
        if m.sum() < 30:
            continue
        errors = residual[cal.track_genre == g]
        radius = (
            float(np.quantile(errors, 0.9, method="higher")) if len(errors) >= 50 else q
        )
        y = test.popularity[m]
        p = prediction[m]
        report["genres"][g] = dict(
            **metrics(y, p),
            radius=radius,
            coverage=float(np.mean(abs(y - p) <= radius)),
            calibration=len(errors),
            genreMeanMAE=float(
                np.mean(abs(y - train.loc[train.track_genre == g, "popularity"].mean()))
            ),
        )
    model.save_model("starter/genre.cbm")
    Path("starter/genre_report.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    train()
