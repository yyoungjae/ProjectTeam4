"""Create per-repetition charts with personal reference bands."""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


PLOT_FEATURES = [
    ("range_of_motion", "Range of motion (degrees)"),
    ("duration_sec", "Repetition duration (seconds)"),
    ("ascent_duration_sec", "Ascent duration (seconds)"),
    ("bottom_torso_angle", "Bottom torso angle (degrees)"),
]


def create_performance_chart(
    per_rep: pd.DataFrame,
    profile: dict,
    output_path: str | Path,
) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    axes_flat = axes.flatten()
    x = per_rep["rep_id"].to_numpy(dtype=float)
    abstained = per_rep.get("quality_status", pd.Series(index=per_rep.index, dtype=str)).eq("abstain").to_numpy()

    for ax, (feature, title) in zip(axes_flat, PLOT_FEATURES):
        values = pd.to_numeric(per_rep[feature], errors="coerce").to_numpy(dtype=float)
        valid = np.isfinite(values)
        ax.plot(x[valid], values[valid], marker="o", linewidth=1.8, label="Measured value")

        # Mark measurements whose overall repetition evaluation was abstained.
        bad = valid & abstained
        if bad.any():
            ax.scatter(x[bad], values[bad], marker="x", s=85, label="Evaluation abstained")

        stats = profile.get("features", {}).get(feature, {})
        median = stats.get("median")
        lower = stats.get("reference_lower")
        upper = stats.get("reference_upper")
        if median is not None:
            ax.axhline(float(median), linestyle="--", linewidth=1.2, label="Personal baseline median")
        if lower is not None and upper is not None:
            ax.axhspan(float(lower), float(upper), alpha=0.15, label="Personal reference band")

        ax.set_title(title)
        ax.set_xlabel("Repetition")
        ax.set_ylabel(title)
        ax.set_xticks(x)
        ax.grid(True, alpha=0.25)
        ax.legend(fontsize=8)

    fig.suptitle("Formfit - Repetition-by-repetition performance changes", fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(output, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return output
