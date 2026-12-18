# Historical reference set

archive.csv.gz is **modified data** from [Yamaç Eren Ay, Spotify Dataset 1921–2020, 600k+ Tracks](https://www.kaggle.com/datasets/yamaerenay/spotify-dataset-19212020-600k-tracks), distributed under the [Community Data License Agreement – Sharing – Version 1.0](CDLA-Sharing-1.0.txt). This same agreement governs the enhanced archive, independently of the code license.

The archive_data.py script selects complete records released from 1990 through 2020, keeps a subset of columns, extracts release year, normalizes names and credits, excludes track IDs in the separate main catalog, removes duplicate IDs and artist/title pairs, and compresses the result. Source popularity values remain unchanged. Different recordings and snapshots can share a title. The first line identifies this adaptation.

Spotify_data.csv in the project root is a separate adaptation of [Maharshi Pandya's Spotify Tracks Dataset](https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset), listed as BSD by the source. See that dataset card for original terms and attribution. It provides the 113 genre labels used by the genre explorer. Its records are excluded from the archive by Spotify ID.

## Catalog expansion

Run `python expand_catalog.py ay.zip asacker.zip` with the original downloads linked here before rebuilding the Bollywood index. extended.csv.gz contains 234,200 additional records adapted from Ay under the same CDLA Sharing 1.0 terms as archive.csv.gz. hindi_films.csv.gz contains 49,040 deduplicated Hindi song, singer and film credits adapted from Asacker under MIT. counts.json summarizes coverage. Artist names may include aliases or shared names.

## Bollywood tempo references

data/bollywood.json is a derived lookup index into the catalog and extended archive. It does not change their genre labels or model training. The source snapshots and their license terms above remain separate. Sources used for matching, in build_bollywood.py argument order:

1. [TarunSingh2002, Most Streamed Bollywood Spotify Songs 2024](https://www.kaggle.com/datasets/tarunsingh2002/most-streamed-bollywood-spotify-songs-2024) (MIT), exact Spotify IDs.
2. [Atul Gaurav, Bollywood Songs](https://www.kaggle.com/datasets/bloggeratul/bollywood-songs) (CC0), song/singer matches.
3. [Asacker, All Bollywood Songs and Albums Dataset 1931–2025](https://www.kaggle.com/datasets/asacker/all-bollywood-songs-and-albums-dataset-19312025) (MIT), song/singer matches.
4. Ay archive linked above (CDLA Sharing 1.0), lead artist name matched to a Bollywood artist tag for the optional broader list only.

Use the four original ZIP downloads as arguments to python build_bollywood.py. Main catalog records take precedence over repeated normalized title and artist strings. The song list includes 910 exact IDs and 6,054 normalized title matches with at least one matching credited name. The latter can include alternate versions, covers and ambiguous names. The additional 5,830 artist matches may include independent and regional tracks. Only positive tempos are eligible. Popularity is taken from the original catalog snapshots.

MIT notices for the two MIT sources above follow. Credit to TarunSingh2002 and Asacker respectively.
Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the
following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial
portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT
LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO
EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE
USE OR OTHER DEALINGS IN THE SOFTWARE.
