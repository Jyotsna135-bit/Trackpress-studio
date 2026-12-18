# SonicLens

**Understand your music before you release it.**

A private mix review workspace for independent artists. Listen to an upload, inspect its spectrogram, compare revisions and explore how similar songs performed in a historical Spotify catalog. Three different questions have three different answers.

| Question | Where to look |
|---|---|
| What can I hear or measure in my recording? | Studio and Compare mixes |
| What score did an existing song have? | Song catalog. Confirm the artist and version. |
| How did tracks with these attributes tend to perform? | Simulator. Edit the inputs and check the uncertainty range. |

![SonicLens studio](preview.png)

## Start locally

No editor required. Install 64-bit Python 3.12 and extract the repository. Windows users with the Python launcher can double-click Start-Windows.bat to create an environment, install the studio dependencies and open a browser. Keep the terminal open. Alternatively run these commands from the project folder.

~~~sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-studio.txt
python launch.py
~~~

In Windows PowerShell use `.venv\Scripts\Activate.ps1` for the activation line. To launch without opening a browser, run `python studio.py` and visit http://127.0.0.1:5050. Install libgomp1 and libsndfile1 if required on Linux, or libomp on macOS. FFmpeg with the Chromaprint muxer is optional. First analysis may take a minute while Numba compiles.

## Try it

1. Press Play on the original After Hours demo. Open the measurements below the spectrogram and download the PDF.
2. Import a WAV, FLAC, OGG or MP3 (4 seconds minimum, 40 MB maximum). Compare two mixes at matched volume. Analysis covers the full track up to 10 minutes. Reimport older recordings for a fresh report. Use Overview to jump to listening cues, Reference tracks for comparisons and Technical details for measurements.
3. Choose a comparison genre in Studio. The middle 50% of historical scores describes that group. Choose Bollywood for 6,964 matched songs or Bollywood artists for 12,794 wider references. Browse eight results per page in order of tempo distance. Statistics stay separate for the two snapshots. See data/README.md for match limitations. A tempo window of ±5 BPM is used when at least 20 songs qualify. The app falls back to the full genre when the beat is unclear or examples are sparse.
4. Search for **Kesariya**. The Brahmastra film recording has a recorded score of 88 in this snapshot. Check the version before simulating a prediction. Scores can differ across releases and dates.
5. In Simulator, set nine audio descriptors or load catalog values. The initial values are editable examples. Spotify's proprietary descriptors cannot be recovered exactly from a file. A guessed score is never assigned to an upload.

### What the signal analysis does

Librosa computes 104 summary features including MFCCs, chroma, spectral contrast, Tonnetz, bandwidth, flatness, rolloff, centroid, zero crossings, RMS and onset strength. Mix notes use measured levels, near-full-scale samples, low-frequency power, timing and transitions. They are rules for listening checks. A high peak alone does not establish distortion. The dominant pitch class is not a musical key detector. PDF export uses standard Helvetica with limited non-Latin support.

Duplicate checking uses an exact digest and, where available, a heuristic Chromaprint comparison within the owner's library. Title lookup uses tags or the filename. For optional external identification set ACOUSTID_KEY to your own AcoustID application key and install compatible FFmpeg. Only after explicit confirmation does the server send the fingerprint and duration to AcoustID. No audio bytes are sent. Check service terms and rate limits before enabling this for others. Matches require review.

## Models and evidence

The main catalog has 81,343 tracks across 113 genres. A separate archive adds 277,293 recordings from 1990–2020. An extension adds 234,200 more recordings. Search covers 592,836 track IDs and 111,450 distinct artist names. The Bollywood page separately indexes 49,040 Hindi film credits across 7,943 film titles. Search by title, singer or film and filter by decade. Credits can overlap with catalog tracks and carry no assumed BPM or popularity. The added data expands discovery without changing model training. These are different snapshots, not a unified longitudinal dataset. See [data sources, changes and licenses](data/README.md).

| Evaluation | Test rows | R² | MAE out of 100 |
|---|---:|---:|---:|
| XGBoost + LightGBM + CatBoost, held-out artists | 16,519 | 0.113 | 14.13 |
| CatBoost with genre, held-out artists | 16,519 | 0.344 | 10.96 |
| Contextual XGBoost, random tracks with artist history | 16,269 | 0.543 | 8.64 |
| Archive XGBoost, 2018–2020 releases after 1990–2017 training | 32,799 | 0.151 | 17.05 |

The first two evaluations split by lead credit and remove training collaborations that share credited artists with held-out rows. Text aliases can remain. The independent ensemble averages three predictions with equal weights. Its SHAP effects are averaged in score units. The 90th percentile absolute calibration residual is 30.25 points. The resulting interval covered 89.2% of test rows. Distribution shifts can reduce coverage. The genre model uses a pooled calibration radius for small groups. Within the Indian subset (78 test songs), genre model MAE was 6.73 versus 5.96 for the training genre mean. Within-genre R² was negative. Genre explorer shows these comparisons.

The contextual estimate uses training artist history and requires a recognized credit and genre. This is not a fair test of an unknown artist. The archive benchmark evaluates release cohorts scored in the same snapshot, not future stream counts. Catalog songs used interactively may have appeared in training. No model predicts a guaranteed hit. No marketing budget, audience or playlist placement labels were available.

### Reproduce

Run from the root. The portable models and reports under starter/ are ready to use.

~~~sh
python validate.py
python genre_model.py
python benchmark.py
~~~

To regenerate the main CSV, run `python prepare_data.py dataset.csv` with the original Pandya file. To rebuild the separate archive and time report run `python archive_data.py path/to/kaggle.zip` with the original Ay download. The archive excludes main catalog IDs and retains one row per artist/title pair within that archive.

For a separate advanced experiment, install `python -m pip install -r requirements.txt` and run `python -m notebook music_popularity_advanced.ipynb`. This uses train.py for five-fold baselines, 50 Optuna trials, MLflow tracking and SHAP plots. Run `mlflow ui` for logs. Published scores above are from the fixed-parameter evaluations, not the optional search.

### Train directly on consented audio

The bundled CSV files have metadata and popularity but no paired recordings. They cannot validate an upload-to-popularity model. The optional paired.py pipeline expects a separate folder with an authorized manifest containing file, artist, popularity and consent columns. Each file path is relative to that folder, each artist credit uses semicolon separators, popularity must be measured consistently on 0–100, and consent must be True. Do not use the private upload database. Keep the folder outside Git. Run `python paired.py /path/to/manifest.csv` after obtaining rights and checking consent. The script rejects exact duplicates and small splits. It extracts the same 104 features, uses held-out artists and saves a local XGBoost model plus evaluation under models/. Review the metrics before enabling it for users. When installed, the studio displays that estimate separately. No such model or performance claim is bundled.

## Accounts and deployment

SQLite is used by default at instance/music.db. Each recording belongs to an isolated guest or registered account. Register before leaving the guest session to retain access. Signing out or losing a guest session can leave inaccessible rows. Delete unwanted recordings first. A random session signing key is generated per process unless SECRET_KEY is set. Passwords use Werkzeug hashing. Audio is stored in the database without application-level encryption. Private uploads are excluded from Git and never automatically used for training. V1 databases are separate and left untouched.

For local Docker Compose with PostgreSQL, create a .env file containing DB_PASSWORD and SECRET_KEY set to different random hex values. Generate each with `python -c "import secrets; print(secrets.token_hex(32))"`. Run `docker compose up --build`. Visit http://127.0.0.1:5050. The Compose configuration binds only to loopback and stores PostgreSQL data in a named volume. For an existing PostgreSQL server set DATABASE_URL using the postgresql+psycopg scheme.

Before public hosting, configure TLS, HTTPS_ONLY=1, ALLOWED_HOSTS with the public hostname, a persistent signing key, encrypted storage and backups, rate limits, quotas, account recovery, guest cleanup and a retention policy. Analysis is synchronous. Use a job queue and isolated workers before scaling. The current Flask implementation is intended for local use and controlled testing.

## Tests

After installing requirements.txt run `python -m unittest`. The application tests use isolated in-memory SQLite by default. Set TEST_DATABASE_URL only to a disposable PostgreSQL database to test the same flows there.

Source code is MIT licensed. Dataset terms are separate.
