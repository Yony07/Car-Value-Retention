"""Train and compare baseline car-retention regressors."""

from __future__ import annotations

import csv
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


TARGET_COLUMN = "retention_ratio"
EXCLUDED_COLUMNS = frozenset(
    {
        TARGET_COLUMN,
        "listing_price",
        "depreciation_percentage",
        "listing_id",
        "listing_url",
        "vin",
        "msrp_source_url",
        "description",
        "original_msrp",
    }
)
MINIMUM_ROWS = 20


class ModelTrainingError(ValueError):
    """Raised when data is insufficient or unsafe for training."""


@dataclass(frozen=True)
class TrainingReport:
    input_rows: int
    training_rows: int
    test_rows: int
    numeric_features: tuple[str, ...]
    categorical_features: tuple[str, ...]
    metrics: dict[str, dict[str, float]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def read_feature_csv(file_path: str | Path) -> list[dict[str, str]]:
    """Read a featured CSV and validate the target column."""

    path = Path(file_path)
    if not path.is_file():
        raise ModelTrainingError(f"Feature CSV file does not exist: {path}")

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            if reader.fieldnames is None:
                raise ModelTrainingError(f"Feature CSV has no header: {path}")
            if TARGET_COLUMN not in set(reader.fieldnames):
                raise ModelTrainingError(
                    f"Missing target column: {TARGET_COLUMN}"
                )
            rows = [dict(row) for row in reader]
    except OSError as error:
        raise ModelTrainingError(f"Unable to read feature CSV: {error}") from error

    if len(rows) < MINIMUM_ROWS:
        raise ModelTrainingError(
            f"Insufficient training data: found {len(rows)} rows; "
            f"need at least {MINIMUM_ROWS}"
        )
    return rows


def _column_types(
    rows: list[dict[str, str]],
) -> tuple[list[str], list[str]]:
    fieldnames = list(rows[0])
    numeric_features: list[str] = []
    categorical_features: list[str] = []

    for column in fieldnames:
        if column in EXCLUDED_COLUMNS:
            continue

        numeric_values = 0
        usable_values = 0
        for row in rows:
            value = str(row.get(column, "")).strip()
            if not value:
                continue
            usable_values += 1
            try:
                number = float(value)
                if math.isfinite(number):
                    numeric_values += 1
            except ValueError:
                pass

        if usable_values > 0 and numeric_values == usable_values:
            numeric_features.append(column)
        else:
            categorical_features.append(column)

    return numeric_features, categorical_features


def train_baseline_models(
    rows: list[dict[str, str]],
    *,
    include_artifacts: bool = False,
) -> tuple[Any, ...]:
    """Train three baseline regressors with train-only preprocessing."""

    if len(rows) < MINIMUM_ROWS:
        raise ModelTrainingError(
            f"Insufficient training data: found {len(rows)} rows; "
            f"need at least {MINIMUM_ROWS}"
        )

    frame = pd.DataFrame(rows)
    frame[TARGET_COLUMN] = pd.to_numeric(
        frame[TARGET_COLUMN],
        errors="coerce",
    )
    frame = frame[np.isfinite(frame[TARGET_COLUMN])].copy()

    if len(frame) < MINIMUM_ROWS:
        raise ModelTrainingError(
            f"Insufficient valid target values: found {len(frame)} rows; "
            f"need at least {MINIMUM_ROWS}"
        )

    candidate_columns = [
        column
        for column in frame.columns
        if column not in EXCLUDED_COLUMNS
    ]
    numeric_features: list[str] = []
    categorical_features: list[str] = []
    for column in candidate_columns:
        converted = pd.to_numeric(frame[column], errors="coerce")
        usable_count = frame[column].fillna("").astype(str).str.strip().ne("").sum()
        if usable_count > 0 and converted.notna().sum() >= usable_count:
            frame[column] = converted
            numeric_features.append(column)
        else:
            categorical_features.append(column)

    if not numeric_features and not categorical_features:
        raise ModelTrainingError("No usable predictor features were found")

    transformers: list[tuple[str, Pipeline, list[str]]] = []
    if numeric_features:
        transformers.append(
            (
                "numeric",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scale", StandardScaler()),
                    ]
                ),
                numeric_features,
            )
        )
    if categorical_features:
        transformers.append(
            (
                "categorical",
                Pipeline(
                    [
                        (
                            "imputer",
                            SimpleImputer(strategy="constant", fill_value="__missing__"),
                        ),
                        (
                            "encode",
                            OneHotEncoder(handle_unknown="ignore"),
                        ),
                    ]
                ),
                categorical_features,
            )
        )

    preprocessor = ColumnTransformer(transformers)
    models = {
        "linear_regression": LinearRegression(),
        "random_forest": RandomForestRegressor(
            n_estimators=200,
            random_state=42,
            n_jobs=-1,
        ),
        "gradient_boosting": GradientBoostingRegressor(random_state=42),
    }

    X = frame[numeric_features + categorical_features]
    y = frame[TARGET_COLUMN].to_numpy(dtype=float)
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
    )

    metrics: dict[str, dict[str, float]] = {}
    fitted_pipelines: dict[str, Pipeline] = {}
    for name, model in models.items():
        pipeline = Pipeline(
            [
                ("preprocess", preprocessor),
                ("model", model),
            ]
        )
        pipeline.fit(X_train, y_train)
        fitted_pipelines[name] = pipeline
        predictions = pipeline.predict(X_test)
        metrics[name] = {
            "MAE": float(mean_absolute_error(y_test, predictions)),
            "RMSE": float(math.sqrt(mean_squared_error(y_test, predictions))),
            "R2": float(r2_score(y_test, predictions)),
        }

    report = TrainingReport(
        input_rows=len(rows),
        training_rows=len(X_train),
        test_rows=len(X_test),
        numeric_features=tuple(numeric_features),
        categorical_features=tuple(categorical_features),
        metrics=metrics,
    )
    if include_artifacts:
        return metrics, report, fitted_pipelines, X_test, y_test
    return metrics, report


def write_metrics_csv(
    file_path: str | Path,
    metrics: dict[str, dict[str, float]],
) -> Path:
    """Write model comparison metrics to CSV."""

    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=["model", "MAE", "RMSE", "R2"],
        )
        writer.writeheader()
        for model_name, values in metrics.items():
            writer.writerow(
                {
                    "model": model_name,
                    "MAE": values["MAE"],
                    "RMSE": values["RMSE"],
                    "R2": values["R2"],
                }
            )
    return path
