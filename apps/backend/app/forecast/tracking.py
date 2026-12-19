"""Log experiment runs to a local MLflow store (ADR-029). Run data lives in experiments/runs/ (git-ignored)."""

from pathlib import Path

import mlflow

RUNS_DIR = Path(__file__).resolve().parents[2] / "experiments" / "runs"


def log_run(experiment: str, run_name: str, params: dict, metrics: dict[str, float],
            dataset_sha256: str, files: list[Path] | None = None) -> None:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{(RUNS_DIR / 'mlflow.db').as_posix()}")
    mlflow.set_experiment(experiment)
    with mlflow.start_run(run_name=run_name):
        mlflow.log_params({**params, "dataset_sha256": dataset_sha256[:12]})
        mlflow.log_metrics({key: float(value) for key, value in metrics.items() if value == value})
        for file in files or []:
            mlflow.log_artifact(str(file))
