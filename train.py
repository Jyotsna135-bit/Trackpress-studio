"""Cross-validation, model search and export."""

import json
import pickle
from pathlib import Path
import matplotlib.pyplot as plt
import mlflow
import numpy as np
import optuna
import shap
from sklearn.model_selection import KFold, train_test_split
from sklearn.metrics import r2_score, mean_absolute_error
from sklearn.preprocessing import StandardScaler
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from lightgbm import LGBMRegressor
from xgboost import XGBRegressor
from features import context, design, load


def prepare(a, b):
    c = context(a)
    x = design(a, c, training=True)
    scale = StandardScaler().set_output(transform="pandas")
    return (
        scale.fit_transform(x),
        a.popularity,
        scale.transform(design(b, c)),
        b.popularity,
        c,
        scale,
    )


def metrics(y, pred):
    return dict(r2=float(r2_score(y, pred)), mae=float(mean_absolute_error(y, pred)))


def explain(model, x, y, out):
    pred = model.predict(x)
    plt.figure(figsize=(6, 5))
    plt.scatter(y, pred, alpha=0.25, s=8)
    plt.plot([0, 100], [0, 100], "k--")
    plt.xlabel("Observed popularity")
    plt.ylabel("Predicted popularity")
    plt.savefig(out / "actual_vs_predicted.png", bbox_inches="tight")
    plt.close()
    values = shap.TreeExplainer(model)(x.iloc[:500])
    for name, plot, v in [
        ("global", shap.plots.bar, values),
        ("beeswarm", shap.plots.beeswarm, values),
        ("waterfall", shap.plots.waterfall, values[0]),
    ]:
        plot(v, show=False)
        plt.savefig(out / f"shap_{name}.png", bbox_inches="tight")
        plt.close()


def train(data, trials=50):
    a, b = train_test_split(data, test_size=0.2, random_state=42)
    folds = [
        prepare(a.iloc[i], a.iloc[j])[:4]
        for i, j in KFold(5, shuffle=True, random_state=42).split(a)
    ]

    def evaluate(model):
        rows = [metrics(v, model.fit(x, y).predict(z)) for x, y, z, v in folds]
        return {k: float(np.mean([r[k] for r in rows])) for k in rows[0]}

    cfg = dict(n_jobs=2, random_state=42)
    results = {}
    mlflow.set_experiment("Music popularity")
    for name, m in [
        ("Mean", DummyRegressor()),
        ("Random Forest", RandomForestRegressor(**cfg, max_depth=14)),
        ("LightGBM", LGBMRegressor(**cfg, verbosity=-1)),
        ("XGBoost", XGBRegressor(**cfg, n_estimators=100)),
    ]:
        with mlflow.start_run(run_name=name):
            results[name] = evaluate(m)
            mlflow.log_params(m.get_params())
            mlflow.log_metrics(results[name])

    def objective(t):
        m = XGBRegressor(
            **cfg,
            max_depth=t.suggest_int("max_depth", 3, 9),
            n_estimators=t.suggest_int("n_estimators", 80, 350),
            learning_rate=t.suggest_float("learning_rate", 0.02, 0.2, log=True),
            subsample=t.suggest_float("subsample", 0.65, 1.0),
        )
        scores = evaluate(m)
        t.set_user_attr("mae", scores["mae"])
        return scores["r2"]

    study = optuna.create_study(
        direction="maximize", sampler=optuna.samplers.TPESampler(seed=42)
    )
    study.optimize(objective, n_trials=trials)
    results["Tuned XGBoost"] = dict(
        r2=study.best_value, mae=study.best_trial.user_attrs["mae"]
    )
    x, y, z, v, c, scale = prepare(a, b)
    out = Path("models")
    out.mkdir(exist_ok=True)
    with mlflow.start_run(run_name="Tuned XGBoost"):
        model = XGBRegressor(**cfg, **study.best_params).fit(x, y)
        report = dict(
            cv=results, test=metrics(v, model.predict(z)), params=study.best_params
        )
        explain(model, z, v, out)
        for name, obj in [("best_model", model), ("scaler", scale)]:
            (out / f"{name}.pkl").write_bytes(pickle.dumps(obj))
        for name, obj in [("context", c), ("features", list(x)), ("summary", report)]:
            (out / f"{name}.json").write_text(json.dumps(obj, indent=2))
        study.trials_dataframe().to_csv(out / "trials.csv", index=False)
        mlflow.log_params(study.best_params)
        mlflow.log_metrics(report["test"])
        mlflow.log_artifacts(str(out))
    return report


if __name__ == "__main__":
    print(train(load("Spotify_data.csv")))
