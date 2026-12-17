# Historical reference set

archive.csv.gz is **modified data** from [Yamaç Eren Ay, Spotify Dataset 1921–2020, 600k+ Tracks](https://www.kaggle.com/datasets/yamaerenay/spotify-dataset-19212020-600k-tracks), distributed under the [Community Data License Agreement – Sharing – Version 1.0](CDLA-Sharing-1.0.txt). This same agreement governs the enhanced archive, independently of the code license.

The archive_data.py script selects complete records released from 1990 through 2020, keeps a subset of columns, extracts release year, normalizes names and credits, excludes track IDs in the separate main catalog, removes duplicate IDs and artist/title pairs, and compresses the result. Source popularity values remain unchanged. Different recordings and snapshots can share a title. The first line identifies this adaptation.

Spotify_data.csv in the project root is a separate adaptation of [Maharshi Pandya's Spotify Tracks Dataset](https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset), listed as BSD by the source. See that dataset card for original terms and attribution. It provides the 113 genre labels used by the genre explorer. Its records are excluded from the archive by Spotify ID.
