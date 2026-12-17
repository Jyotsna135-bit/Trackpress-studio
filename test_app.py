import io
import unittest
import librosa
import numpy as np
import pandas as pd
import soundfile as sf
from streamlit.testing.v1 import AppTest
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

    def test_controls(self):
        app = AppTest.from_file("app.py", default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.slider), 9)
        app.button[1].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.slider(key="tempo").value, 86.0)
