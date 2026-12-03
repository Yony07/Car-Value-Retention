"""Create model-evaluation charts and permutation-importance reports."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from sklearn.inspection import permutation_importance

from ..models.training import train_baseline_models


class VisualizationError(ValueError):
    """Raised when model visualizations cannot be generated."""


def read_feature_rows(file_path: str | Path) -> list[dict[str, str]]:
    path = Path(file_path)
    if not path.is_file():
        raise VisualizationError(f"Feature CSV file does not exist: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames is None:
            raise VisualizationError(f"Feature CSV has no header: {path}")
        rows = [dict(row) for row in reader]
    if not rows:
        raise VisualizationError("Feature CSV contains no rows")
    return rows


def generate_visualizations(
    rows: list[dict[str, str]],
    output_directory: str | Path,
) -> dict[str, Any]:
    """Generate metric comparison, predicted-vs-actual, and importance charts."""

    output_dir = Path(output_directory)
    output_dir.mkdir(parents=True, exist_ok=True)

    metrics, report, pipelines, X_test, y_test = train_baseline_models(
        rows,
        include_artifacts=True,
    )
    model_names = list(metrics)

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    for axis, metric_name in zip(axes, ("MAE", "RMSE", "R2")):
        values = [metrics[name][metric_name] for name in model_names]
        axis.bar(model_names, values)
        axis.set_title(metric_name)
        axis.tick_params(axis="x", rotation=25)
    fig.tight_layout()
    metrics_path = output_dir / "model_metrics.png"
    fig.savefig(metrics_path, dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    for axis, model_name in zip(axes, model_names):
        predictions = pipelines[model_name].predict(X_test)
        axis.scatter(y_test, predictions, alpha=0.7)
        limits = [
            min(float(np.min(y_test)), float(np.min(predictions))),
            max(float(np.max(y_test)), float(np.max(predictions))),
        ]
        axis.plot(limits, limits, linestyle="--", color="black")
        axis.set_title(model_name)
        axis.set_xlabel("Actual retention")
        axis.set_ylabel("Predicted retention")
    fig.tight_layout()
    actual_path = output_dir / "predicted_vs_actual.png"
    fig.savefig(actual_path, dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    for axis, model_name in zip(axes, model_names):
        pipeline = pipelines[model_name]
        result = permutation_importance(
            pipeline,
            X_test,
            y_test,
            scoring="neg_mean_absolute_error",
            n_repeats=5,
            random_state=42,
            n_jobs=-1,
        )
        model_feature_names = list(pipeline.feature_names_in_)
        importance_values = result.importances_mean
        if len(model_feature_names) > len(importance_values):
            model_feature_names = model_feature_names[: len(importance_values)]
        order = np.argsort(importance_values)[:10]
        axis.barh(
            np.asarray(model_feature_names)[order],
            importance_values[order],
        )
        axis.set_title(f"{model_name} importance")
        axis.set_xlabel("Permutation MAE increase")
    fig.tight_layout()
    importance_path = output_dir / "feature_importance.png"
    fig.savefig(importance_path, dpi=150)
    plt.close(fig)

    return {
        "metrics": str(metrics_path),
        "predicted_vs_actual": str(actual_path),
        "feature_importance": str(importance_path),
        "training_report": report.to_dict(),
    }
