"""Make lookup lists for tempo comparisons. See data/README.md for the source ZIPs."""
from collections import defaultdict
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile
import pandas as pd


def clean(s):
    return re.sub(r'[^a-z0-9]', '', str(s).casefold())


def title(s):
    return clean(re.split(r'\s*\(|\s+-\s+',str(s))[0])


def build(hits, atoz, films, archive):
    ids=set(pd.read_csv(hits).track_spotify_id.dropna())
    pairs=defaultdict(set)

    def collect(titles, credits):
        for song, singers in zip(titles, credits):
            for name in re.split('[,;&]',str(singers)):
                if len(clean(name))>=5:
                    pairs[title(song)].add(clean(name))

    df=pd.read_csv(atoz,encoding_errors='replace')
    collect(df['Song Name'],df['Singer Name'])
    with ZipFile(films) as z:
        for path in z.namelist():
            if path.startswith('data/raw/songs data/') and path.endswith('.csv'):
                df=pd.read_csv(z.open(path))
                collect(df.song_title,df.song_singers)
    artists=pd.read_csv(ZipFile(archive).open('artists.csv'))
    tagged=set(artists.loc[artists.genres.str.contains('bollywood',na=False),'name'])
    music=pd.concat([pd.read_csv('Spotify_data.csv'),pd.read_csv('data/archive.csv.gz',skiprows=1),pd.read_csv('data/extended.csv.gz',skiprows=1)])
    groups={'id':[], 'credit':[], 'artist':[]}
    seen=set()
    for r in music.itertuples():
        if r.tempo<=0:
            continue
        key=title(r.track_name)
        names=r.artist.split(';')
        if r.track_id in ids:
            group='id'
        elif len(key)>=5 and key in pairs and any(clean(n) in pairs[key] for n in names):
            group='credit'
        elif names[0] in tagged:
            group='artist'
        else:
            continue
        identity=(clean(r.track_name),clean(r.artist))
        if identity not in seen:
            groups[group].append(r.track_id)
            seen.add(identity)
    for name, keys in groups.items():
        q=music[music.track_id.isin(keys)]
        print(name,len(q),sum(abs(q.tempo-112.3)<=5))
    Path('data/bollywood.json').write_text(json.dumps(groups,indent=1))


if __name__=='__main__':
    build(*sys.argv[1:])
