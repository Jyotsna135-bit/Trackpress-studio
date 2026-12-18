"""SonicLens • recording analysis and separate catalog simulator."""

import io
import os
import json
import secrets
import textwrap
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import lightgbm as lgb
from catboost import CatBoostRegressor
from flask import Flask, request, abort, send_file, session
from reportlab.pdfgen import canvas
from xgboost import XGBRegressor, DMatrix
from features import DEFAULT, design
from audio import describe, matches
import library as lib

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=41 * 1024**2,
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=os.getenv("HTTPS_ONLY") == "1",
    TRUSTED_HOSTS=["localhost", "127.0.0.1", "[::1]"]
    + list(filter(None, os.getenv("ALLOWED_HOSTS", "").split(","))),
)


def read(name):
    return json.loads((ROOT / "starter" / f"{name}.json").read_text())


catalog = pd.read_csv(ROOT / "Spotify_data.csv")
archive = pd.concat([pd.read_csv(ROOT / "data" / filename, skiprows=1)
                     for filename in ("archive.csv.gz","extended.csv.gz")],ignore_index=True)
films = pd.read_csv(ROOT / "data/hindi_films.csv.gz",skiprows=1,keep_default_na=False)
film_index=(films.track_name+" "+films.artist+" "+films.film).str.casefold()
counts=json.loads((ROOT/"data/counts.json").read_text())
catalog["year"] = 0
archive["track_genre"] = ""
music = pd.concat([catalog, archive], ignore_index=True).fillna("")
index = (music.track_name + " " + music.artist).str.casefold()
report = read("independent_report")
history = read("context")
genre_report = read("genre_report")
genre_model = CatBoostRegressor()
genre_model.load_model(str(ROOT / "starter/genre.cbm"))
xgb = XGBRegressor(n_jobs=2)
xgb.load_model(ROOT / "starter/independent.json")
light = lgb.Booster(model_file=str(ROOT / "starter/independent.txt"))
cat = CatBoostRegressor()
cat.load_model(str(ROOT / "starter/independent.cbm"))
contextual = XGBRegressor(n_jobs=2)
contextual.load_model(ROOT / "starter/catalog.json")


@app.before_request
def guard():
    if request.method not in ("GET", "HEAD") and request.headers.get("X-Studio") != "1":
        abort(403)


@app.after_request
def private(r):
    # Windows file associations may label JS as text/plain, blocked by nosniff.
    if request.endpoint == "static" and r.status_code in (200, 206, 304):
        types = {".svg": "image/svg+xml", ".js": "text/javascript", ".css": "text/css", ".wav": "audio/wav"}
        mime = types.get(Path(request.path).suffix.lower())
        if mime:
            r.mimetype = mime
    r.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
        }
    )
    return r


@app.get("/")
def home():
    lib.owner()
    return app.send_static_file("index.html")


@app.get("/config")
def config():
    return dict(
        identify=bool(os.getenv("ACOUSTID_KEY")),
        name=session.get("name"),
        genres=history["genres"],
        defaults=DEFAULT,
        independent=report,
        genreModel={k: genre_report[k] for k in ("r2", "mae", "rows")},
        commercial=read("catalog_report")["holdout"],
        total=len(music), counts=counts,
        time=json.loads((ROOT / "data/time.json").read_text()),
    )


@app.post("/account/<action>")
def account(action):
    return lib.authenticate(action, request.json)


@app.get("/artists")
def artists():
    q = request.args.get("q", "").casefold()
    return [s for s in history["artists"] if q in s.casefold()][:15]


def simulate(d):
    try:
        v = {k: float(d[k]) for k in DEFAULT}
        for k, value in v.items():
            low, high = {"tempo": (0, 300), "loudness": (-60, 6)}.get(k, (0, 1))
            if not low <= value <= high:
                abort(400)
    except (TypeError, KeyError, ValueError):
        abort(400)
    frame = pd.DataFrame([v])
    x = design(frame, {})
    parts = xgb.get_booster().predict(DMatrix(x), pred_contribs=True)[0].astype(float)
    parts += light.predict(x, pred_contrib=True, num_threads=1)[0]
    from catboost import Pool

    parts += cat.get_feature_importance(Pool(x), type="ShapValues", thread_count=1)[0]
    parts /= 3
    score = float(parts.sum())
    radius = report["radius"]
    result = dict(
        score=round(score, 1),
        low=max(0, round(score - radius, 1)),
        high=min(100, round(score + radius, 1)),
        factors=dict(zip(x.columns, parts.tolist())),
        base=float(parts[-1]),
    )
    genre = d.get("track_genre", "")
    artist = d.get("artist", "")
    if genre and genre not in history["genres"]:
        abort(400)
    if genre in genre_report["genres"]:
        from genre_model import inputs

        frame["track_genre"] = genre
        model_stats = genre_report["genres"][genre]
        prediction = float(genre_model.predict(inputs(frame), thread_count=1)[0])
        result["byGenre"] = dict(score=round(prediction, 1), **model_stats)
    if genre in history["genres"] and artist in history["artists"]:
        frame["artist"] = artist
        frame["track_genre"] = genre
        result["context"] = round(
            float(contextual.predict(design(frame, history))[0]), 1
        )
    ref = catalog[catalog.track_genre == genre] if genre else catalog
    if len(ref):
        delta = (ref[list(DEFAULT)] - pd.Series(v)) / catalog[list(DEFAULT)].std().clip(
            lower=0.01
        )
        nearest = delta.pow(2).mean(axis=1).nsmallest(6).index
        result["similar"] = records(ref.loc[nearest])
    return result


@app.post("/predict")
def predict():
    return simulate(request.json)


def records(d):
    return d[
        [
            "track_name",
            "artist",
            "popularity",
            "track_genre",
            "year",
            "track_id",
            *DEFAULT,
        ]
    ].to_dict("records")


@app.get("/search")
def search():
    term = request.args.get("q", "").strip().casefold()[:150]
    if len(term) < 2:
        return []
    subset = music[index.str.contains(term, regex=False)]
    return records(
        subset.assign(
            exact=subset.track_name.str.casefold().str.split(" (", regex=False).str[0]
            == term
        )
        .sort_values(["exact", "popularity"], ascending=False)
        .head(20)
    )


@app.get("/films")
def film_catalog():
    q=request.args.get("q","").strip().casefold()[:120]
    decade=request.args.get("decade",0,type=int)
    page=max(0,request.args.get("page",0,type=int))
    match=films[film_index.str.contains(q,regex=False)] if q else films
    if decade:
        match=match[match.year.between(decade,decade+9)]
    size=15
    return dict(total=len(match), page=page, rows=match.iloc[page*size:page*size+size].to_dict("records"),
                pages=(len(match)+size-1)//size)


@app.get("/market")
def market():
    g = request.args.get("genre", "indian")
    group = catalog[catalog.track_genre == g]
    if group.empty:
        abort(400)
    return dict(
        count=len(group),
        typical=group[[*DEFAULT, "popularity"]].median().to_dict(),
        top=records(group.nlargest(8, "popularity")),
        model=genre_report["genres"].get(g),
    )


@app.get("/tracks")
def tracks():
    return lib.listing()


@app.post("/tracks")
def upload():
    f = request.files["audio"]
    mime = {
        "mp3": "audio/mpeg",
        "wav": "audio/wav",
        "flac": "audio/flac",
        "ogg": "audio/ogg",
    }.get(f.filename.lower().split(".")[-1])
    if not mime:
        abort(400)
    raw = f.read()
    f.close()
    if len(raw) > 40 * 1024**2:
        abort(413)
    try:
        r = describe(raw)
    except (RuntimeError, ValueError, OSError):
        abort(422)
    title = r["title"] or Path(f.filename).stem[:180]
    return dict(id=lib.store(title, mime, raw, r))


@lru_cache(maxsize=1)
def demo():
    return describe((ROOT / "static/afterhours.wav").read_bytes())


def analysis(key):
    if key == 0:
        return "After Hours", demo()
    r = lib.get(key)
    return r.title, r.report


@app.get("/report/<int:key>")
def report_view(key):
    title, r = analysis(key)
    found = []
    for other in lib.listing():
        if key != other["id"] and matches(r, lib.get(other["id"]).report):
            found.append(other["title"])
    return dict(
        **{k: v for k, v in r.items() if k not in ("fingerprint", "digest", "title")},
        title=title,
        duplicates=found,
        chromaprint=bool(r["fingerprint"]),
    )


@app.get("/tracks/<int:key>")
def playback(key):
    row = lib.get(key, body=True)
    return send_file(io.BytesIO(row.body), mimetype=row.mime, conditional=True)


@app.delete("/tracks/<int:key>")
def delete(key):
    return lib.get(key, remove=True)


@app.get("/pdf/<int:key>")
def pdf(key):
    title, r = analysis(key)
    file = io.BytesIO()
    c = canvas.Canvas(file)
    c.setTitle("SonicLens - Mix report")
    c.setFillColorRGB(.08,.07,.11)
    c.rect(0,735,596,110,fill=1,stroke=0)
    c.setFillColorRGB(.99,.74,.49)
    c.setFont("Helvetica-Bold",24)
    c.drawString(46,790,"SonicLens")
    c.setFont("Helvetica",11)
    c.drawString(46,764,"Understand your music before you release it.")
    c.setFillColorRGB(.12,.12,.17)
    lines = [
        "MIX REVIEW",
        "",
        title,
        r["artist"],
        "",
        "RECORDING MEASUREMENTS",
    ]
    lines.extend(
        f"{k}    {v if v is not None else 'Unavailable'}"
        for k, v in r["metrics"].items()
    )
    lines.extend(
        [
            "",
            "LISTENING NOTES",
            *r["notes"],
            "",
            "Measurements describe the analyzed excerpt only.",
            "A song cannot be classified as a commercial hit from this analysis.",
        ]
    )
    y = 704
    for line in lines:
        for s in textwrap.wrap(line, 76) or [""]:
            if y < 60:
                c.showPage()
                y = 790
            c.setFont("Helvetica-Bold" if s.isupper() else "Helvetica", 11)
            c.drawString(48, y, s)
            y -= 19
    c.save()
    file.seek(0)
    return send_file(
        file,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="SonicLens-Mix-Report.pdf",
    )


@app.post("/identify/<int:key>")
def identify(key):
    import subprocess
    from recognition import identify

    if not os.getenv("ACOUSTID_KEY") or not request.json.get("consent"):
        abort(403)
    raw = (
        lib.get(key, body=True).body
        if key
        else (ROOT / "static/afterhours.wav").read_bytes()
    )
    try:
        return identify(raw)
    except (OSError, ValueError, subprocess.SubprocessError):
        abort(502)


@lru_cache(maxsize=1)
def bollywood_groups():
    ids = json.loads((ROOT / "data/bollywood.json").read_text())
    songs = music[music.track_id.isin(ids["id"] + ids["credit"])]
    wider = music[music.track_id.isin(ids["artist"])]
    return {"bollywood": songs, "bollywood-artists": pd.concat([songs, wider])}


def tempo_matches(genre, tempo, page):
    if genre in ("bollywood", "bollywood-artists"):
        group = bollywood_groups()[genre]
    else:
        group = catalog[catalog.track_genre == genre]
    if group.empty or page < 0 or page > len(group):
        abort(400)
    close = group[abs(group.tempo - tempo) <= 5] if tempo else group
    filtered = bool(tempo and len(close) >= 20)
    if not filtered:
        close = group
    if tempo:
        ranked = close.assign(distance=(close.tempo-tempo).abs()).sort_values(
            ["distance", "track_id"])
    else:
        ranked = close.sort_values(["track_name", "track_id"])
    stats = []
    for archive_flag, subset in close.groupby(close.year > 0):
        stats.append(dict(source="Archive" if archive_flag else "Main catalog",
                          count=len(subset), median=float(subset.popularity.median()),
                          quartiles=subset.popularity.quantile([.25,.75]).tolist()))
    size = 8
    return dict(count=len(close), total=len(group), tempoFiltered=filtered,
                tempo=tempo, snapshots=stats, page=page, pages=(len(close)+size-1)//size,
                examples=records(ranked.iloc[page*size:(page+1)*size]))


@app.get("/reference/<int:key>")
def reference(key):
    _, r = analysis(key)
    result = tempo_matches(request.args.get("genre", "bollywood"),
                           r["metrics"]["Tempo (BPM)"], request.args.get("page",0,type=int))
    # Keep tempo as the baseline. Timbre requires paired audio that the catalogs lack.
    if (ROOT / "models/paired_report.json").is_file():
        summary = json.loads((ROOT / "models/paired_report.json").read_text())
        model = XGBRegressor(n_jobs=2)
        model.load_model(ROOT / "models/paired.json")
        x = pd.DataFrame([r["features"]])[model.get_booster().feature_names]
        result["paired"] = dict(score=round(float(model.predict(x)[0]), 1), **summary)
    return result


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050)
