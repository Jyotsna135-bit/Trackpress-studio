"""Local, single-user Trackpress studio."""
import io
import json
import sqlite3
from pathlib import Path
from contextlib import closing
import pandas as pd
from flask import Flask, request, abort, send_file
from xgboost import XGBRegressor, DMatrix
from features import design, DEFAULT
from audio import analyze

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=41*1024**2, TRUSTED_HOSTS=['localhost','127.0.0.1','[::1]'])
DB = ROOT/'instance'/'tracks.sqlite3'


def read(name):
    return json.loads((ROOT/'starter'/f'{name}.json').read_text())


context = read('context')
models = {}
for name in ['audio','catalog']:
    models[name] = XGBRegressor(n_jobs=2)
    models[name].load_model(ROOT/'starter'/f'{name}.json')


def query(sql, args=()):
    DB.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('PRAGMA secure_delete=ON')
        db.execute("""CREATE TABLE IF NOT EXISTS tracks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, mime TEXT,
            audio BLOB, settings TEXT, score INTEGER,
            created TEXT DEFAULT CURRENT_TIMESTAMP)""")
        db.row_factory = sqlite3.Row
        cursor = db.execute(sql,args)
        return [dict(r) for r in cursor]


@app.before_request
def local_only():
    if request.method != 'GET' and request.headers.get('X-Studio') != '1':
        abort(403)


@app.after_request
def private(response):
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    return response


@app.get('/')
def home():
    return app.send_static_file('index.html')


@app.get('/config')
def config():
    return dict(defaults=DEFAULT,genres=context['genres'],catalog=read('catalog_report'),audio=read('report'))


@app.get('/artists')
def artists():
    term=request.args.get('q','').lower()
    return [s for s in context['artists'] if term in s.lower()][:20]


def predict(d):
    try:
        values = {k:float(d[k]) for k in DEFAULT}
        for k,v in values.items():
            low,high={'tempo':(0,300),'loudness':(-60,6)}.get(k,(0,1))
            if not low<=v<=high:
                abort(400)
        artist=str(d.get('artist','')).strip()[:250]
        genre=str(d.get('track_genre',''))
    except (KeyError,TypeError,ValueError,AttributeError):
        abort(400)
    if genre and genre not in context['genres']:
        abort(400)
    known=artist in context['artists']
    mode='catalog' if known or genre else 'audio'
    values.update(artist=artist,track_genre=genre)
    x=design(pd.DataFrame([values]),context if mode=='catalog' else {})
    parts=models[mode].get_booster().predict(DMatrix(x),pred_contribs=True)[0]
    return dict(mode=mode,known=known,settings=values,base=float(parts[-1]),
                score=max(0,min(100,round(float(parts.sum())))),
                factors={k:float(v) for k,v in zip(x.columns,parts)})


@app.post('/predict')
def score():
    return predict(request.json)


@app.get('/tracks')
def library():
    rows=query('SELECT id,title,settings,score,created FROM tracks ORDER BY id DESC')
    for row in rows:
        row['settings']=json.loads(row['settings'])
    return rows


@app.post('/tracks')
def upload():
    f=request.files['audio']
    mime={'mp3':'audio/mpeg','wav':'audio/wav','flac':'audio/flac','ogg':'audio/ogg'}.get(f.filename.lower().split('.')[-1])
    if not mime:
        abort(400)
    raw=f.read()
    if len(raw)>40*1024**2:
        abort(413)
    try:
        measures=analyze(raw)
    except (RuntimeError,ValueError,OSError):
        abort(422)
    result=predict({**DEFAULT,**measures})
    row=query('INSERT INTO tracks(title,mime,audio,settings,score) VALUES (?,?,?,?,?) RETURNING id',
              (Path(f.filename).stem[:180],mime,raw,json.dumps(result['settings']),result['score']))[0]
    return dict(**row,measures=measures)


@app.get('/tracks/<int:key>')
def playback(key):
    rows=query('SELECT audio,mime FROM tracks WHERE id=?',(key,))
    if not rows:
        abort(404)
    return send_file(io.BytesIO(rows[0]['audio']),mimetype=rows[0]['mime'],conditional=True)


@app.put('/tracks/<int:key>')
def update(key):
    result=predict(request.json)
    if not query('UPDATE tracks SET settings=?,score=? WHERE id=? RETURNING id',
                 (json.dumps(result['settings']),result['score'],key)):
        abort(404)
    return result


@app.delete('/tracks/<int:key>')
def delete(key):
    query('DELETE FROM tracks WHERE id=?',(key,))
    return {},200


if __name__=='__main__':
    app.run(host='127.0.0.1',port=5050)
