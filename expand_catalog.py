"""Extend search without changing the original training and validation snapshots."""
import ast
import gzip
import json
import sys
from pathlib import Path
from zipfile import ZipFile
import pandas as pd
from features import DEFAULT

def save(frame,name,notice):
    with gzip.open('data/'+name+'.csv.gz','wt',encoding='utf8',compresslevel=5) as f:
        f.write('# '+notice+' | See data/README.md\n')
        frame.to_csv(f,index=False)

def credits(d):
    return set(d.artist.str.casefold().str.split(';').explode().str.strip().dropna())-{''}

def build(archive,films):
    original=pd.concat([pd.read_csv('Spotify_data.csv'),pd.read_csv('data/archive.csv.gz',skiprows=1)])
    with ZipFile(archive) as z:
        d=pd.read_csv(z.open('tracks.csv'),usecols=['id','name','artists','release_date','popularity',*DEFAULT])
    d['year']=pd.to_numeric(d.pop('release_date').str[:4],errors='coerce')
    d=d.dropna().rename(columns={'id':'track_id','name':'track_name'})
    d=d[~d.year.between(1990,2020)&~d.track_id.isin(original.track_id)].copy()
    d['artist']=d.pop('artists').apply(lambda a:';'.join(ast.literal_eval(a)))
    d.year=d.year.astype(int)
    def key(x):
        return (x.track_name.str.strip()+'|'+x.artist.str.strip()).str.casefold()
    d=d[d.artist.ne('')&~key(d).isin(key(original))].drop_duplicates('track_id')
    d=d[~key(d).duplicated()]
    save(d,'extended','Modified extract of tracks.csv by Yamac Eren Ay, CDLA-Sharing-1.0')
    with ZipFile(films) as z:
        def combine(folder):
            return pd.concat([pd.read_csv(z.open(f)) for f in z.namelist() if f.startswith('data/raw/'+folder+' data/') and f.endswith('.csv')])
        albums=combine('albums')
        print(albums.album_category.value_counts().head())
        songs=combine('songs')
    a=albums[albums.album_category.eq('Hindi, Film')].drop_duplicates('album_uuid')
    f=songs.merge(a,on='album_uuid')[['song_title','song_singers','album_title','album_year']].dropna()
    f.columns=['track_name','artist','film','year']
    f['artist']=f.artist.str.replace(r'\s*,\s*',';',regex=True)
    f=f[f.artist.str.strip().str.casefold().isin(['unknown','various artists','-',''])==False]
    f['year']=pd.to_numeric(f.year,errors='coerce')
    f=f[f.year.between(1931,2025)].copy()
    f.year=f.year.astype(int)
    f=f[~(key(f)+'|'+f.film.str.casefold()).duplicated()].sort_values('year',ascending=False)
    save(f,'hindi_films','Modified Hindi film credits by Asacker, MIT')
    alltracks=pd.concat([original,d])
    stats=dict(old=len(original),tracks=len(alltracks),artists=len(credits(alltracks)),oldArtists=len(credits(original)),films=f.film.nunique(),filmCredits=len(f),singers=len(credits(f)))
    print(stats)
    Path('data/counts.json').write_text(json.dumps(stats,indent=2))

if __name__=='__main__':
    build(*sys.argv[1:])
