import io
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
import sqlalchemy as sa
import os
import studio
import library as lib


class StudioTest(unittest.TestCase):
    def setUp(self):
        engine = sa.create_engine(os.getenv("TEST_DATABASE_URL", "sqlite://"))
        lib.meta.create_all(engine)
        patcher = patch.object(lib, "engine", engine)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(engine.dispose)
        self.client = studio.app.test_client()
        self.headers = {"X-Studio": "1"}

    def upload(self):
        audio = Path("static/afterhours.wav").read_bytes()
        r = self.client.post(
            "/tracks",
            headers=self.headers,
            data={"audio": (io.BytesIO(audio), "demo.wav")},
        )
        self.assertEqual(r.status_code, 200)
        return str(r.json["id"])

    def test_privacy(self):
        key = self.upload()
        other = studio.app.test_client()
        for prefix in ("tracks", "report", "reference", "pdf"):
            self.assertEqual(other.get("/" + prefix + "/" + key).status_code, 404)
        path = "/tracks/" + key
        self.assertEqual(other.delete(path, headers=self.headers).status_code, 404)
        self.assertEqual(self.client.delete(path).status_code, 403)
        self.assertEqual(
            self.client.get(path).data, Path("static/afterhours.wav").read_bytes()
        )
        self.assertTrue(self.client.get("/pdf/" + key).data.startswith(b"%PDF"))
        r = self.client.get("/report/" + key).json
        self.assertGreaterEqual(len(r["features"]), 100)
        self.assertNotIn("fingerprint", r)
        self.assertEqual(
            self.client.delete(path, headers=self.headers).status_code, 200
        )
        self.assertEqual(self.client.get(path).status_code, 404)

    def test_login_and_duplicates(self):
        self.upload()
        key = self.upload()
        self.assertEqual(self.client.get("/report/" + key).json["duplicates"], ["demo"])
        user = dict(name=uuid4().hex, password=uuid4().hex)

        def account(action, info):
            return self.client.post(
                "/account/" + action, json=info, headers=self.headers
            ).status_code

        self.assertEqual(account("register", user), 200)
        self.assertEqual(account("logout", {}), 200)
        self.assertEqual(self.client.get("/tracks").json, [])
        self.assertEqual(account("login", dict(user, password="invalid-password")), 401)
        self.assertEqual(account("login", user), 200)
        self.assertEqual(len(self.client.get("/tracks").json), 2)

    def test_reject_bad_file(self):
        r = self.client.post(
            "/tracks",
            headers=self.headers,
            data={"audio": (io.BytesIO(b"bad"), "broken.wav")},
        )
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.client.get("/tracks").json, [])

    def test_lookup(self):
        results = self.client.get("/search?q=Kesariya").json
        self.assertTrue(
            any(
                r["popularity"] == 88 and "Arijit Singh" in r["artist"] for r in results
            )
        )
        self.assertEqual(self.client.get("/market?genre=unknown").status_code, 400)
        self.assertEqual(
            self.client.post("/identify/0", headers=self.headers, json={}).status_code,
            403,
        )

    def test_shap(self):
        d = {**studio.DEFAULT, "artist": "Ed Sheeran", "track_genre": "pop"}
        r = studio.simulate(d)
        x = studio.design(studio.pd.DataFrame([d]), {})
        pred = (
            studio.xgb.predict(x)[0]
            + studio.light.predict(x)[0]
            + studio.cat.predict(x)[0]
        ) / 3
        self.assertAlmostEqual(r["base"] + sum(r["factors"].values()), pred, places=4)
        self.assertEqual(studio.simulate(studio.DEFAULT)["score"], r["score"])
        self.assertIn("context", r)
        self.assertIn("byGenre", r)
        self.assertLess(r["low"], pred)
        self.assertGreater(r["high"], pred)

    def test_bollywood_tempo(self):
        first = studio.tempo_matches("bollywood", 112.3, 0)
        second = studio.tempo_matches("bollywood", 112.3, 1)
        self.assertEqual(first["count"], 812)
        self.assertEqual(first["total"], 6964)
        self.assertEqual(sum(s["count"] for s in first["snapshots"]), first["count"])
        rows = first["examples"] + second["examples"]
        self.assertEqual(len({r["track_id"] for r in rows}), 16)
        gaps = [abs(r["tempo"]-112.3) for r in rows]
        self.assertEqual(gaps, sorted(gaps))
        self.assertLessEqual(max(gaps), 5)
        self.assertEqual(studio.tempo_matches("bollywood-artists",112.3,0)["count"],1355)
        self.assertFalse(studio.tempo_matches("indian",None,0)["tempoFiltered"])

    def test_film_browser(self):
        rows=self.client.get('/films?q=arijit%20singh&decade=2010').json
        self.assertGreater(rows['total'],15)
        for row in rows['rows']:
            self.assertTrue(2010<=row['year']<=2019)
            self.assertIn('arijit singh',row['artist'].lower())
            self.assertNotIn('popularity',row)
        self.assertEqual(studio.music.track_id.nunique(),592836)
        self.assertEqual(len(studio.films),49040)
