import io
import unittest
import librosa
import numpy as np
import pandas as pd
import soundfile as sf
from audio import analyze
from features import DEFAULT, context, design


class Tests(unittest.TestCase):
    def test_click_track(self):
        b = io.BytesIO()
        sf.write(b, librosa.clicks(times=np.arange(0, 10, 0.5)), 22050, format="WAV")
        self.assertAlmostEqual(analyze(b.getvalue())["tempo"], 120, delta=4)

    def test_artist_excludes_self(self):
        d = pd.DataFrame([dict(DEFAULT, artist="a", popularity=p) for p in [20, 80]])
        x = design(d, context(d), training=True)
        np.testing.assert_allclose(
            x.artist_mean_pop, [(80 + 5 * 33) / 6, (20 + 5 * 33) / 6]
        )
        d.loc[0, "popularity"] = 99
        updated = design(d, context(d), training=True)
        self.assertEqual(x.artist_mean_pop.iloc[0], updated.artist_mean_pop.iloc[0])

    def test_studio(self):
        from studio import app

        with app.test_client() as client:
            with client.get("/") as page:
                self.assertIn(b"Music Popularity Predictor", page.data)
            self.assertEqual(len(client.get("/config").json["defaults"]), 9)
