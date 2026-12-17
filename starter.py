"""Build the portable, audio-only edition."""

import json
import sys
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_absolute_error
from xgboost import XGBRegressor
from features import load, design

if __name__ == "__main__":
    d = load(sys.argv[1])
    train, test = train_test_split(d, random_state=42)
    model = XGBRegressor(n_estimators=180, max_depth=6, learning_rate=0.08, n_jobs=2)
    model.fit(design(train, {}), train.popularity)
    pred = model.predict(design(test, {}))
    report = dict(
        train=len(train),
        test=len(test),
        r2=r2_score(test.popularity, pred),
        mae=mean_absolute_error(test.popularity, pred),
    )
    print(report)
    Path("starter").mkdir(exist_ok=True)
    model.save_model("starter/audio.json")
    Path("starter/report.json").write_text(json.dumps(report, indent=2))
