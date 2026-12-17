import base64
import json
import math
import pickle
from pathlib import Path

import pandas as pd
import streamlit as st
from xgboost import XGBRegressor, DMatrix
from features import DEFAULT, design

st.set_page_config(
    page_title="Music Popularity Predictor · Music popularity",
    page_icon="🎛️",
    layout="wide",
)
st.html("<style>" + Path("style.css").read_text() + "</style>")


@st.cache_resource
def load_model(custom, stamp):
    if custom:
        root = Path("models")
        model, scale = [
            pickle.loads((root / f"{name}.pkl").read_bytes())
            for name in ("best_model", "scaler")
        ]
        return (
            model,
            scale,
            json.loads((root / "context.json").read_text()),
            json.loads((root / "summary.json").read_text())["test"],
        )
    model = XGBRegressor()
    model.load_model("starter/audio.json")
    return model, None, {}, json.loads(Path("starter/report.json").read_text())


def illustration(svg, name, cls=""):
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ')
    data = base64.b64encode(svg.encode()).decode()
    return f'<img class="{cls}" alt="{name}" src="data:image/svg+xml;base64,{data}">'


ARM = illustration(
    """<svg viewBox="0 0 120 260"><circle cx="90" cy="30" r="27" fill="#222"/>
    <circle cx="90" cy="30" r="18" fill="#999"/><path d="M90 30 V157 L34 224" fill="none" stroke="#222" stroke-width="12"/>
    <path d="M90 30 V157 L34 224" fill="none" stroke="#eeeae0" stroke-width="6"/>
    <circle cx="90" cy="30" r="7" fill="#222"/><g transform="translate(34 224) rotate(40)">
    <rect x="-11" y="-22" width="22" height="38" rx="3" fill="#222"/><rect x="-8" y="10" width="16" height="9" fill="#ff7744"/></g></svg>""",
    "",
    "arm",
)


def radar(values):
    keys = [
        "energy",
        "valence",
        "acousticness",
        "liveness",
        "speechiness",
        "danceability",
    ]

    def point(i, r):
        angle = i * math.pi / 3
        return 210 + r * math.sin(angle), 135 - r * math.cos(angle)

    def polygon(radii, fill, stroke):
        pts = " ".join("%g,%g" % point(i, r) for i, r in enumerate(radii))
        return f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}"/>'

    svg = (
        '<svg viewBox="0 0 420 275" width="100%" role="img" aria-label="Audio profile">'
    )
    for r in range(25, 101, 25):
        svg += polygon([r] * 6, "none", "#c9c5bb")
    for i, k in enumerate(keys):
        x, y = point(i, 100)
        svg += f'<path d="M210 135 L{x} {y}" stroke="#ccc8be"/>'
        x, y = point(i, 119)
        anchor = "middle" if i % 3 == 0 else "start" if i < 3 else "end"
        svg += f'<text fill="#aaa" x="{x}" y="{y + 5}" text-anchor="{anchor}" font-size="14">{k.title()}</text>'
    st.html(
        illustration(
            svg
            + polygon([values[k] * 100 for k in keys], "#825aea55", "#6945d3")
            + "</svg>",
            "Audio profile",
            "radar",
        )
    )


custom = Path("models/summary.json").exists()
source = Path("models/summary.json" if custom else "starter/audio.json")
model, scale, context, report = load_model(custom, source.stat().st_mtime)
logo = "".join(f'<i style="height:{h}px"></i>' for h in [13, 25, 33, 21, 12])
st.html(f"""<div class="mast"><div class="brand"><span class="logo">{logo}</span>Music Popularity Predictor</div>
<span class="micro">Music popularity predictor</span></div>
<div class="headline">How will it <em>play?</em></div>
<div class="subtitle">Dial in your track or load a recording to estimate its Spotify popularity.</div>""")

state = st.session_state
for key, value in DEFAULT.items():
    state.setdefault(key, value)
left, right = st.columns([1.06, 1], gap="large")
with left:
    st.html('<div class="section">Track controls</div>')
    with st.expander("＋   Load audio   ·   MP3, WAV, FLAC, OGG"):
        upload = st.file_uploader(
            "Recording",
            type=["wav", "mp3", "flac", "ogg"],
            label_visibility="collapsed",
        )
        st.caption(
            "Estimates tempo and RMS loudness from up to 90 seconds. Other controls stay as set."
        )
        if upload:
            st.audio(upload, format=upload.type)
            if st.button("Analyze recording"):
                try:
                    with st.spinner("Listening for the beat…"):
                        from audio import analyze

                        measures = analyze(upload.getvalue())
                    state.update(measures)
                    st.success(
                        "Applied " + ", ".join(f"{k} {v}" for k, v in measures.items())
                    )
                    if "tempo" not in measures:
                        st.warning("No steady beat found. Set tempo manually.")
                except (ValueError, RuntimeError, OSError):
                    st.error("Use a readable, audible track of at least four seconds.")
    presets = {
        "Dance": [0.88, 0.93, 0.78, 0.03, 0.15, 0.05, 0.14, 128.0, -4.0],
        "Acoustic": [0.48, 0.31, 0.54, 0.92, 0.01, 0.04, 0.12, 86.0, -14.0],
        "Hip-hop": [0.81, 0.66, 0.49, 0.14, 0.0, 0.32, 0.2, 98.0, -7.0],
        "Reset": list(DEFAULT.values()),
    }
    with st.container(horizontal=True, gap="small"):
        for name, vals in presets.items():
            if st.button(name):
                state.update(dict(zip(DEFAULT, vals)))
    values = {}
    for i, key in enumerate(DEFAULT):
        if i % 2 == 0 and i < 8:
            cols = st.columns(2, gap="medium")
        lo, hi, step = {"tempo": (0.0, 300.0, 0.1), "loudness": (-60.0, 6.0, 0.1)}.get(
            key, (0.0, 1.0, 0.01)
        )
        name = {"tempo": "Tempo · BPM", "loudness": "Loudness · dB"}.get(
            key, key.title()
        )
        with cols[i % 2] if i < 8 else st.container():
            values[key] = st.slider(
                name, lo, hi, step=step, key=key, format="%.1f" if hi > 1 else "%.2f"
            )
    if "genres" in context:
        values["track_genre"] = st.selectbox("Genre", context["genres"])
    if "artists" in context:
        values["artist"] = st.selectbox(
            "Artist",
            [""] + sorted(context["artists"]),
            format_func=lambda a: a or "Unknown",
        )
    if "year" in context:
        values["year"] = st.number_input("Release year", value=context["year"])

x = design(pd.DataFrame([values]), context)
if scale is not None:
    x = scale.transform(x)
parts = model.get_booster().predict(DMatrix(x), pred_contribs=True)[0]
score = max(0, min(100, round(float(parts.sum()))))
verdict, color = (
    ("Hit", "#caf468")
    if score >= 75
    else ("Solid", "#ffcc54")
    if score >= 50
    else ("Average", "#ff8354")
    if score >= 25
    else ("Needs work", "#ff9ca9")
)
with right:
    st.html(f"""<div class="deck" style="--label:{color}">
    <div class="line micro"><span>● &nbsp; Popularity score</span><span>33 ⅓ RPM</span></div>
    <div class="record"><div class="label"><small>MPP</small><div class="score">{score}</div><small>OUT OF 100</small></div></div>
    {ARM}
    <div class="readout"><span class="verdict"><span class="dot"></span>{verdict}</span>
    <span>{values["tempo"]:g} BPM &nbsp; / &nbsp; {values["loudness"]:g} dB</span></div></div>""")
    st.caption(
        f"{'Custom' if custom else 'Audio-only'} XGBoost · Average test error {report['mae']:.1f} points. This estimates historical scores and can’t predict future streams."
    )
st.html('<div class="rule"></div>')
a, b = st.columns(2, gap="large")
with a:
    st.html('<div class="section">What moved the score?</div>')
    st.caption(f"SHAP contributions in points from a baseline of {parts[-1]:.1f}")
    rows = sorted(zip(x.columns, parts[:-1]), key=lambda p: abs(p[1]), reverse=True)
    bars = ""
    for name, value in rows[:6]:
        width = abs(value) / max(abs(rows[0][1]), 0.001) * 50
        offset = 50 - width if value < 0 else 50
        hue = "#dd5727" if value < 0 else "#6945d3"
        bars += f'<div class="bar"><span>{name.replace("_", " ").capitalize()}</span><div class="axis"><div style="margin-left:{offset}%;width:{width}%;background:{hue}"></div></div><b>{value:+.2f}</b></div>'
    st.html(bars)
    with st.expander("All contributions"):
        st.dataframe(pd.DataFrame(rows, columns=["Feature", "Points"]), hide_index=True)
with b:
    st.html('<div class="section">Audio profile</div>')
    radar(values)
