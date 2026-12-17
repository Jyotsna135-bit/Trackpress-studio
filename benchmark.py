import json
from pathlib import Path
from sklearn.model_selection import KFold, train_test_split
from sklearn.metrics import mean_absolute_error, r2_score
from xgboost import XGBRegressor
from features import load, context, design


def fit(a, b, save=False):
    c = context(a)
    model = XGBRegressor(
        n_estimators=220, max_depth=6, learning_rate=0.09, n_jobs=2, random_state=42
    )
    model.fit(design(a, c, True), a.popularity)
    p = model.predict(design(b, c))
    if save:
        model.save_model("starter/catalog.json")
        Path("starter/context.json").write_text(json.dumps(c))
    return dict(r2=r2_score(b.popularity, p), mae=mean_absolute_error(b.popularity, p))


if __name__ == "__main__":
    d = load("Spotify_data.csv")
    a, b = train_test_split(d, test_size=0.2, random_state=42)
    folds = []
    for i, j in KFold(5, shuffle=True, random_state=42).split(a):
        folds.append(fit(a.iloc[i], a.iloc[j]))
        print(folds[-1], flush=True)
    result = dict(
        train=len(a),
        test=len(b),
        folds=folds,
        cv={k: sum(f[k] for f in folds) / 5 for k in folds[0]},
        holdout=fit(a, b, True),
    )
    print(result)
    Path("starter/catalog_report.json").write_text(json.dumps(result, indent=2))
