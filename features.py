"""Audio inputs and the common training/inference transform."""

import numpy as np
import pandas as pd

DEFAULT = dict(
    danceability=0.76,
    energy=0.82,
    valence=0.68,
    acousticness=0.12,
    instrumentalness=0.02,
    speechiness=0.06,
    liveness=0.17,
    tempo=122.0,
    loudness=-6.0,
)
TARGET = "popularity"


def load(path):
    d = pd.read_csv(path)
    d.columns = d.columns.str.strip().str.lower()
    d = d.loc[:, ~d.columns.str.startswith("unnamed")].copy()
    if "artist" not in d:
        for k in ["artists", "artist_name"]:
            if k in d:
                d["artist"] = d[k]
                break
    if "year" not in d and "release_date" in d:
        d["year"] = d.release_date.astype(str).str[:4]
    if "track_popularity" in d and TARGET not in d:
        d[TARGET] = d.track_popularity
    for k in [*DEFAULT, TARGET, "year"]:
        if k in d:
            d[k] = pd.to_numeric(d[k], errors="coerce")
        elif k != "year":
            raise ValueError(f"Missing column {k}")
    d = d.replace([np.inf, -np.inf], np.nan).dropna(subset=[*DEFAULT, TARGET])
    d = d[d.popularity.between(0, 100)].drop_duplicates()
    if "track_id" in d:
        d = d[d.track_id.isna() | ~d.track_id.duplicated()]
    if "artist" in d:
        d["artist"] = d.artist.fillna("").str.strip()
    if "year" in d and d.year.isna().all():
        del d["year"]
    return d.reset_index(drop=True)


def context(d):
    c = {}
    if "track_genre" in d:
        c["genres"] = sorted(d.track_genre.dropna().unique().tolist())
    if "artist" in d:
        g = d[d.artist != ""].groupby("artist").popularity.agg(["sum", "count"])
        c.update(artists=g.to_dict("index"), mean=float(d.popularity.mean()))
    if "year" in d:
        c.update(year=int(d.year.median()), recent=int(d.year.max()) - 4)
    return c


def design(d, c, training=False):
    x = d[list(DEFAULT)].copy()
    x["energy_valence"] = d.energy * d.valence
    x["dance_energy"] = d.danceability * d.energy
    x["acoustic_energy_gap"] = (d.acousticness - d.energy).abs()
    x["loudness_norm"] = (d.loudness + 60) / 60
    x["speech_ratio"] = d.speechiness / (d.energy + 0.01)
    if "year" in c:
        year = d.year.fillna(c["year"])
        x["decade"] = year // 10 * 10
        x["is_recent"] = (year >= c["recent"]).astype(float)
    if "artists" in c:
        stats = [c["artists"].get(a, {}) for a in d.artist]
        count = np.array([s.get("count", 0) for s in stats])
        total = np.array([s.get("sum", 0.0) for s in stats])
        prior = 33.0
        if training:
            known = count > 0
            total -= d.popularity.to_numpy() * known
            count -= known
        x["artist_mean_pop"] = (total + 5 * prior) / (count + 5)
        x["artist_song_count"] = count
    if "genres" in c:
        labels = pd.Categorical(d.track_genre, categories=c["genres"])
        encoded = pd.get_dummies(labels, prefix="genre", dtype=float)
        encoded.index = d.index
        x = pd.concat([x, encoded], axis=1)
    return x.astype(float)
