"""Build a separate historical reference set from Yamaç Eren Ay's tracks.csv."""

import ast
import gzip
import json
import sys
import zipfile
from pathlib import Path
import pandas as pd
from features import DEFAULT
from sklearn.metrics import mean_absolute_error, r2_score
from xgboost import XGBRegressor

if __name__ == "__main__":
    with zipfile.ZipFile(sys.argv[1]) as z:
        d = pd.read_csv(
            z.open("tracks.csv"),
            usecols=["id", "name", "artists", "release_date", "popularity", *DEFAULT],
        )
    d["year"] = pd.to_numeric(d.pop("release_date").str[:4], errors="coerce")
    d = d.dropna().rename(columns={"id": "track_id", "name": "track_name"})
    d = d[
        d.year.between(1990, 2020)
        & ~d.track_id.isin(pd.read_csv("Spotify_data.csv").track_id)
    ]
    d["artist"] = d.pop("artists").apply(lambda a: ";".join(ast.literal_eval(a)))
    d = (
        d[d.artist.ne("")]
        .drop_duplicates("track_id")
        .drop_duplicates(["artist", "track_name"])
    )
    d.year = d.year.astype(int)
    notice = "# Modified extract of tracks.csv by Yamac Eren Ay, CDLA-Sharing-1.0. See data/README.md"
    Path("data/archive.csv.gz").write_bytes(
        gzip.compress((notice + "\n" + d.to_csv(index=False)).encode(), mtime=0)
    )
    a, b = d[d.year <= 2017], d[d.year > 2017]
    m = XGBRegressor(n_estimators=150, max_depth=6, n_jobs=2, learning_rate=0.08)
    m.fit(a[list(DEFAULT)], a.popularity)
    p = m.predict(b[list(DEFAULT)])
    report = dict(
        train=len(a),
        test=len(b),
        mae=mean_absolute_error(b.popularity, p),
        r2=r2_score(b.popularity, p),
    )
    print(report)
    Path("data/time.json").write_text(json.dumps(report, indent=2))
