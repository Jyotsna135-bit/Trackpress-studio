import io
import librosa
import soundfile as sf
import numpy as np


def analyze(raw):
    with sf.SoundFile(io.BytesIO(raw)) as f:
        if f.channels > 8 or f.samplerate > 192000:
            raise ValueError('Unsupported recording format')
        y = f.read(min(60*f.samplerate, 6_000_000//f.channels),
                   dtype='float32', always_2d=True).mean(axis=1)
        sr = 22050
        y = librosa.resample(y, orig_sr=f.samplerate, target_sr=sr)
    if len(y) < sr*4 or not np.isfinite(y).all() or np.max(abs(y)) < .0001:
        raise ValueError('Choose at least four seconds of audible music.')
    bpm, beats = librosa.beat.beat_track(y=y, sr=sr)
    db = 20*np.log10(np.sqrt(np.mean(y*y)) + 1e-8)
    values = dict(loudness=float(np.clip(db,-60,6)),
                  energy=round(float(np.clip((db+36)/32,0,1)),2))
    if len(beats) >= 4:
        values['tempo'] = float(np.clip(np.asarray(bpm).item(),0,300))
    return {k:round(v,2) for k,v in values.items()}
