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

    def test_windows_static_types(self):
        from unittest.mock import patch
        from studio import app

        with patch("mimetypes.guess_type", return_value=("text/plain", None)):
            for asset, mime in [("studio.js", "text/javascript"), ("studio.css", "text/css")]:
                with app.test_client().get("/static/" + asset) as response:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.mimetype, mime)
                    self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

    def test_studio(self):
        from studio import app

        with app.test_client() as client:
            with client.get("/") as page:
                self.assertIn(b"SonicLens", page.data)
            self.assertEqual(len(client.get("/config").json["defaults"]), 9)

    def test_late_audio(self):
        from audio import describe
        b=io.BytesIO()
        sr=8000
        y=np.zeros(100*sr,dtype='float32')
        y[-sr*6:]=.5*np.sin(2*np.pi*440*np.arange(sr*6)/sr)
        sf.write(b,y,sr,format='WAV')
        report=describe(b.getvalue())
        self.assertEqual(report['metrics']['Analyzed (s)'],100)
        self.assertGreater(report['cues'][0]['seconds'],90)
