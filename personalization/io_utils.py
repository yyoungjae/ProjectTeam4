"""CSV loading and schema validation for Role-1 combined_features files."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable
import numpy as np
import pandas as pd

from .config import REQUIRED_COLUMNS


def load_feature_csv(path: str | Path) -> pd.DataFrame:
    csv_path = Path(path)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    # utf-8-sig also handles the BOM written by Role-1's to_csv(encoding=...).
    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(
            f"{csv_path.name}: required columns are missing: {', '.join(missing)}"
        )
    if df.empty:
        raise ValueError(f"{csv_path.name}: CSV contains no repetition rows.")

    numeric_columns = [column for column in REQUIRED_COLUMNS]
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    before = len(df)
    # rep_id is essential for ordering. Other missing values are retained so
    # the quality evaluator can decide whether to caution or abstain.
    df = df.dropna(subset=["rep_id"]).copy()
    dropped = before - len(df)
    if df.empty:
        raise ValueError(f"{csv_path.name}: no rows with a valid rep_id remain.")

    df["rep_id"] = df["rep_id"].astype(int)
    df = df.sort_values("rep_id").reset_index(drop=True)
    df.attrs["source_file"] = csv_path.name
    df.attrs["dropped_rows"] = dropped
    return df


def load_many_feature_csv(paths: Iterable[str | Path]) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in paths:
        df = load_feature_csv(path)
        df = df.copy()
        df["source_file"] = Path(path).name
        frames.append(df)

    if not frames:
        raise ValueError("At least one baseline CSV path is required.")

    combined = pd.concat(frames, ignore_index=True)
    combined["baseline_row_id"] = range(1, len(combined) + 1)
    return combined


def finite_numeric_values(series: pd.Series) -> np.ndarray:
    values = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    return values[np.isfinite(values)]
