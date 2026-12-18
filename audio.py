"""Local DSP. Analyze a bounded prefix and preserve measurement units."""

import io
import hashlib
import numpy as np
import librosa
import soundfile as sf
from mutagen import File

SR = 22050


def decode(raw):
    with sf.SoundFile(io.BytesIO(raw)) as f:
        if f.channels > 8 or not 8000 <= f.samplerate <= 192000:
            raise ValueError("Unsupported recording format")
        if f.frames > 600 * f.samplerate:
            raise ValueError("Recordings longer than ten minutes are unsupported")
        duration = f.frames / f.samplerate
        parts = []
        peak = clipped = 0
        for samples in f.blocks(blocksize=f.samplerate*2, dtype="float32",always_2d=True):
            if not np.isfinite(samples).all():
                raise ValueError("Non-finite samples")
            peak=max(peak,float(np.max(abs(samples))))
            clipped+=int(np.sum(abs(samples)>=.9999))
            parts.append(samples.mean(axis=1))
        if not parts or duration<4 or peak<.0001:
            raise ValueError("Choose at least four seconds of audible music.")
        mono=np.concatenate(parts)
        del parts
        if np.max(abs(mono)) < 0.0001:
            raise ValueError("Silent downmix")
        y = librosa.resample(mono, orig_sr=f.samplerate, target_sr=SR)
        return y, peak, clipped, duration


def describe(raw):
    y, peak, clipped, length = decode(raw)
    F = librosa.feature
    seconds = len(y) / SR
    # Preserve beat resolution while bounding the temporary STFT for long mixes.
    blocks=np.array_split(y,int(np.ceil(seconds/60)))
    strength=np.concatenate([librosa.onset.onset_strength(y=b,sr=SR) for b in blocks])
    hop=512*max(1,int(np.ceil(seconds/100)))
    bpm, beats = librosa.beat.beat_track(onset_envelope=strength, sr=SR)
    tempo = round(float(np.asarray(bpm).item()), 1) if len(beats) >= 4 else None
    rms = F.rms(y=y)[0]
    db = 20 * np.log10(np.maximum(rms, 1e-7))
    active = db[db >= db.max() - 50]
    level = 20 * np.log10(float(np.sqrt(np.mean(y * y))) + 1e-8)
    spread = float(np.ptp(np.percentile(active, [10, 90])))
    S = np.abs(librosa.stft(y,hop_length=hop))
    mel = librosa.power_to_db(F.melspectrogram(S=S**2, sr=SR, n_mels=64), ref=np.max)
    chroma = F.chroma_stft(S=S**2, sr=SR)
    centroid = F.spectral_centroid(S=S, sr=SR)[0]
    groups = {
        "MFCC": F.mfcc(S=mel, n_mfcc=20),
        "Chroma": chroma,
        "Contrast": F.spectral_contrast(S=S, sr=SR),
        "Tonnetz": F.tonnetz(chroma=chroma),
        "Bandwidth": F.spectral_bandwidth(S=S, sr=SR),
        "Flatness": F.spectral_flatness(S=S),
        "Rolloff": F.spectral_rolloff(S=S, sr=SR),
        "Centroid": [centroid],
        "Zero crossings": F.zero_crossing_rate(y),
        "RMS": [rms],
        "Onset strength": [strength],
    }
    features = {
        f"{name} {i + 1} {stat}": round(float(fn(row)), 6)
        for name, rows in groups.items()
        for i, row in enumerate(rows)
        for stat, fn in [("mean", np.mean), ("sd", np.std)]
    }
    interval = np.diff(beats)
    notes = []
    if clipped:
        notes.append(
            f"{clipped} channel samples reached near full scale. Listen around the loudest passages and check your limiter before exporting."
        )
    if spread < 4:
        notes.append(
            f"The central 80% of active frames span only {spread:.1f} dB. Compare with a lighter compression setting at matched volume."
        )
    if db[0] < -55:
        start = float(np.argmax(db > -55) * 512 / SR)
        if start > 2:
            notes.append(
                f"The first {start:.1f} seconds are very quiet. Check the start trim if the pause is unintentional."
            )
    if tempo is None:
        notes.append(
            "No reliable beat grid. Enter tempo manually if the song has a steady pulse."
        )
    if len(interval) > 3 and interval.std() / interval.mean() > 0.13:
        notes.append(
            "Detected beat spacing varies. Check the timing by ear before quantizing live instruments."
        )
    hz = librosa.fft_frequencies(sr=SR)
    power = np.mean(S**2,axis=1)
    low = float(100 * power[hz < 150].sum() / max(float(power.sum()), 1e-12))
    if low > 60:
        notes.append(f"{low:.0f}% of spectral power sits below 150 Hz. Compare the bass and kick on headphones and a small speaker before changing EQ.")
    else:
        notes.append(f"{low:.0f}% of spectral power sits below 150 Hz. When comparing mixes, match loudness first so extra bass does not simply sound louder.")
    if tempo and len(beats)>16:
        notes.append(f"Tap along at {tempo:g} BPM. Check whether half or double that tempo fits the phrasing better before comparing similar tracks.")
    chunks = np.array_split(db, max(2, int(seconds // 4)))
    levels = [round(float(np.median(c)), 1) for c in chunks]
    i = int(np.argmax(abs(np.diff(levels))))
    notes.append(
        f"Largest median level transition near {(i + 1) * seconds / len(levels):.1f}s ({levels[i]:.1f} to {levels[i + 1]:.1f} dBFS). Listen across it on small speakers."
    )

    # Suggest time-coded listening points without assuming a musical section label.
    width=seconds/len(levels)
    def cue(index, label):
        return {"seconds": round(index*width,2), "label":label}
    cues=[cue(int(np.argmax(levels)),"Loudest passage"),cue(i+1,"Largest level change")]
    if clipped:
        cues.insert(0,{"seconds":round(float(np.argmax(abs(y)))/SR,2),"label":"Peak in mono mix"})
    # Broad energy bands, normalized within the analyzed recording.
    bands=[round(100*float(power[(hz>=lo)&(hz<hi)].sum())/max(float(power.sum()),1e-12),2)
           for lo,hi in [(0,150),(150,2000),(2000,12000)]]

    def tag(name):
        try:
            f = File(io.BytesIO(raw), easy=True)
            return str(f.get(name, [""])[0])[:150] if f else ""
        except Exception:
            return ""

    image = np.stack(
        [np.max(s, axis=1) for s in np.array_split(mel, 120, axis=1)], axis=1
    )
    return dict(
        cues=cues,bands=bands,
        fingerprint=fingerprint(y[:90*SR]),
        metrics={
            "Duration (s)": round(length, 1),
            "Analyzed (s)": round(seconds, 1),
            "Tempo (BPM)": tempo,
            "RMS (dBFS)": round(level, 2),
            "Peak (dBFS)": round(float(20 * np.log10(peak)), 2),
            "Near-limit samples": clipped,
            "Power below 150 Hz (%)": round(low,1),
            "Active spread (dB)": round(spread, 2),
            "Centroid (Hz)": round(float(centroid.mean())),
            "Dominant pitch class": "C C♯ D D♯ E F F♯ G G♯ A A♯ B".split()[
                int(chroma.mean(axis=1).argmax())
            ],
        },
        notes=notes,
        levels=levels,
        features=features,
        spectrum=image.round().astype(int).tolist(),
        title=tag("title"),
        artist=tag("artist"),
        digest=hashlib.sha256(raw).hexdigest(),
    )


def analyze(raw):
    m = describe(raw)["metrics"]
    result = {"loudness": float(np.clip(m["RMS (dBFS)"], -60, 6))}
    if m["Tempo (BPM)"] is not None:
        result["tempo"] = m["Tempo (BPM)"]
    return result


def fingerprint(y):
    """Chromaprint on decoded PCM, without sending user audio over the network."""
    import subprocess

    try:
        p = subprocess.run(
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
                "raw",
                "pipe:1",
            ],
            input=(np.clip(y, -1, 1) * 32767).astype("<i2").tobytes(),
            timeout=12,
            capture_output=True,
            check=True,
        )
        return np.frombuffer(p.stdout, dtype="<u4").tolist()
    except (OSError, subprocess.SubprocessError):
        return []


def matches(a, b):
    if a["digest"] == b["digest"]:
        return True
    left, right = a.get("fingerprint", []), b.get("fingerprint", [])
    if min(len(left), len(right)) < 80:
        return False
    for shift in range(-8, 9):
        pairs = list(zip(left[max(0, shift) :], right[max(0, -shift) :]))[:400]
        if sum((x ^ y).bit_count() for x, y in pairs) < 3 * len(pairs):
            return True
    return False
