# Trackpress

Local music analysis studio built with Flask, SQLite, librosa and XGBoost. Import a recording, explore a popularity estimate and see which features moved the score. Includes a playable original demo and two trained models.

![Studio with waveform, score and feature controls](preview.png)

## Start the studio

Use Python 3.12 from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-studio.txt
python studio.py
```

On Windows PowerShell activate with `.venv\Scripts\Activate.ps1`. Open http://127.0.0.1:5050 in a modern browser. Linux may require libgomp1 and libsndfile1. On macOS install libomp if XGBoost cannot load OpenMP. No API keys or training required.

- **Studio** plays the recording and exposes nine adjustable audio descriptors. The demo uses illustrative settings. Choose an artist from the suggestions or select a genre to use the catalog model. Reset restores the last saved settings. Save persists changes for imported songs.
- **Import audio** accepts WAV, MP3, FLAC or OGG files up to 40 MB. Choose at least four seconds of audible music. Playback support depends on browser codecs.
- **Library** searches recordings by name or artist. Open any track to play it or update its settings. Delete removes the recording and its associated record.
- **Track insights** shows the audio profile and signed SHAP contributions from the XGBoost baseline. The displayed score is rounded and clipped to 0–100. Illustrative labels start at 0 (Needs work), 25 (Average), 50 (Solid) and 75 (Hit).
- **Model report** compares validation and test performance.

### Storage and audio

This is a single-user localhost application. The server creates instance/tracks.sqlite3 on first use. It stores audio bytes, title, media type, settings, score and upload time. There is no login or encryption. Keep the server local and keep the database out of Git. Back up the database with the server stopped. Deleting a recording does not affect your original file or backups.

Librosa analyzes up to the first minute, resampled to mono at 22,050 Hz. Beat tracking estimates tempo. RMS amplitude in dBFS approximates loudness. A clipped linear mapping from −36 to −4 dBFS approximates energy. No reliable beat leaves tempo at its default. Other descriptors start at editable defaults. These proxies differ from Spotify’s internal features. Numba compilation can slow the first import. Scores from uploaded files have not been independently validated against Spotify.

## Dataset

Spotify_data.csv includes 81,343 tracks, 14 columns, 113 genres and 31,437 distinct artist credits. Adapted from [Maharshi Pandya’s Spotify Tracks Dataset](https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset), which lists BSD licensing. See the original dataset card for terms and attribution. The catalog contains metadata only. Popularity values come from the source.

Cleaning drops missing required values and invalid targets, keeps the first occurrence of each track ID, then keeps one row per artist/title pair. A multi-genre track retains its first listed genre. This can bias genre comparisons. No synthetic popularity labels are used.

## Results

| XGBoost evaluation | Rows evaluated | R² | MAE (points) |
|---|---:|---:|---:|
| Catalog, five-fold mean | 65,074 | 0.513 | 8.89 |
| Catalog, held-out test | 16,269 | 0.543 | 8.64 |
| Audio only, held-out test | 20,336 | 0.139 | 14.32 |

Catalog uses an 80/20 random split and five-fold validation inside the training set. Genre indicators and artist statistics are computed within each training fold. Training rows exclude their own popularity from artist means, smoothed with five observations at a fixed prior of 33. Validation and test rows use only the associated training partition. Audio-only uses a separate 75/25 split. Both use seed 42. Detailed scores are in starter/catalog_report.json and starter/report.json.

These are historical popularity estimates. Random splits allow shared artists across partitions. Unknown artists, missing genres and future releases may behave differently. Neither model establishes causality or forecasts stream counts.

## Reproduction and experiments

To rebuild from the original 114,000-row dataset, download dataset.csv from the source above. Skip the first command to use the bundled cleaned CSV. Restart the studio after retraining.

```bash
python prepare_data.py dataset.csv
python starter.py Spotify_data.csv
python benchmark.py
```

For the optional Streamlit interface, tests and advanced training pipeline install all dependencies.

```bash
python -m pip install -r requirements.txt
python -m unittest
python -m streamlit run app.py
python -m notebook music_popularity_advanced.ipynb
```

The standalone Streamlit interface uses the audio model by default and does not save uploads. The notebook includes exploratory plots and calls train.py. Run it or use python train.py for a separate experiment with mean, Random Forest, LightGBM and XGBoost baselines. The default Optuna search runs 50 trials with five folds. It can take considerable time. View logged experiments with mlflow ui.

Training exports the tuned model, scaler, feature names, context, summary, trial history and diagnostic figures under models/. The Streamlit app loads these files automatically. Only load trusted pickle files. The main Flask studio always reads the portable JSON models in starter/. Reported scores above are from the bundled fixed-parameter models.

## License

MIT for source code. Dataset terms are separate as described above.
