import sys
from features import load, DEFAULT

if __name__ == "__main__":
    d = load(sys.argv[1])
    d = d.dropna(subset=["track_id", "track_name", "track_genre"])
    d = d[d.artist.ne("")].drop_duplicates(["artist", "track_name"])
    d[
        ["track_id", "track_name", "artist", "track_genre", *DEFAULT, "popularity"]
    ].to_csv("Spotify_data.csv", index=False)
    print(d.shape, d.artist.nunique())
