"""Optional genuinely paired audio model. Only read a supplied consented training directory."""

from pathlib import Path
import json
import sys
import numpy as np
import pandas as pd
from xgboost import XGBRegressor
from audio import describe
from validate import split, metrics


def fit(path):
    path = Path(path).resolve()
    d = pd.read_csv(path)
    if not d.consent.eq(True).all() or not d.popularity.between(0, 100).all():
        raise ValueError(
            "Every file requires consent=True and measured popularity from 0 to 100."
        )
    if d.artist.isna().any() or d.artist.nunique() < 20:
        raise ValueError("Supply at least 20 credited artists.")
    features = []
    hashes = set()
    for f in d.file:
        file = (path.parent / f).resolve()
        if not file.is_relative_to(path.parent) or "instance" in file.parts:
            raise ValueError("Only use dedicated training files.")
        r = describe(file.read_bytes())
        if r["digest"] in hashes:
            raise ValueError("Duplicate audio")
        hashes.add(r["digest"])
        features.append(r["features"])
    x = pd.DataFrame(features)
    pool, test = split(d)
    train, cal = split(pool)
    if min(len(test), len(cal), len(train)) < 30:
        raise ValueError("Need at least 30 tracks in each split.")
    m = XGBRegressor(
        n_estimators=150, max_depth=4, learning_rate=0.05, n_jobs=2, random_state=42
    )
    m.fit(x.loc[train.index], train.popularity)
    residual = abs(m.predict(x.loc[cal.index]) - cal.popularity)
    q = float(np.quantile(residual, 0.9, method="higher"))
    pred = m.predict(x.loc[test.index])
    summary = dict(
        **metrics(test.popularity, pred),
        radius=q,
        coverage=float(np.mean(abs(test.popularity - pred) <= q)),
    )
    Path("models").mkdir(exist_ok=True)
    m.save_model("models/paired.json")
    Path("models/paired_report.json").write_text(json.dumps(summary, indent=2))
    print(summary)


if __name__ == "__main__":
    fit(sys.argv[1])
