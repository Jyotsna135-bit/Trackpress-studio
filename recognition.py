"""Optional, explicit opt-in acoustic identification."""

import json
import os
import subprocess
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import numpy as np
from audio import decode, SR


def identify(raw):
    y, _, _, duration = decode(raw)
    if duration < 12:
        raise ValueError("At least twelve seconds needed")
    fingerprint = (
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "s16le",
                "-ar",
                str(SR),
                "-ac",
                "1",
                "-i",
                "pipe:0",
                "-f",
                "chromaprint",
                "-fp_format",
                "base64",
                "pipe:1",
            ],
            input=(np.clip(y, -1, 1) * 32767).astype("<i2").tobytes(),
            capture_output=True,
            timeout=15,
            check=True,
        )
        .stdout.decode()
        .strip()
    )
    payload = urlencode(
        dict(
            client=os.environ["ACOUSTID_KEY"],
            duration=round(duration),
            fingerprint=fingerprint,
            meta="recordings",
        )
    ).encode()
    req = Request("https://api.acoustid.org/v2/lookup", data=payload)
    with urlopen(req, timeout=12) as stream:
        result = json.load(stream)
    if result.get("status") != "ok":
        raise ValueError("Identification unavailable")
    return [
        dict(
            title=r.get("title", ""),
            artists=", ".join(a["name"] for a in r.get("artists", [])),
            similarity=match.get("score"),
        )
        for match in result["results"][:4]
        for r in match.get("recordings", [])[:3]
        if r.get("title")
    ]
