import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import studio


class StudioTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = patch.object(studio, 'DB', Path(tmp.name)/'test.db')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = studio.app.test_client()
        self.headers = {'X-Studio':'1'}

    def test_library(self):
        audio = Path('static/afterhours.wav').read_bytes()
        upload = self.client.post('/tracks', headers=self.headers,
                                  data={'audio':(io.BytesIO(audio),'demo.wav')})
        self.assertEqual(upload.status_code,200)
        path = '/tracks/'+str(upload.json['id'])
        self.assertEqual(self.client.get(path).data,audio)
        values = {**studio.DEFAULT,'track_genre':'pop'}
        self.assertEqual(self.client.put(path,json=values,headers=self.headers).json['mode'],'catalog')
        self.assertEqual(studio.app.test_client().get('/tracks').json[0]['settings']['track_genre'],'pop')
        self.assertEqual(self.client.delete(path).status_code,403)
        self.client.delete(path,headers=self.headers)
        self.assertEqual(self.client.get(path).status_code,404)

    def test_reject_bad_file(self):
        r = self.client.post('/tracks',headers=self.headers,
                             data={'audio':(io.BytesIO(b'bad'),'broken.wav')})
        self.assertEqual(r.status_code,422)
        self.assertEqual(self.client.get('/tracks').json,[])

    def test_shap(self):
        for extra in [{},{'track_genre':'pop','artist':'Ed Sheeran'}]:
            result = studio.predict({**studio.DEFAULT,**extra})
            self.assertEqual(round(result['base']+sum(result['factors'].values())),result['score'])
