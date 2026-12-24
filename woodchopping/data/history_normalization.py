"""Historical cutting-time normalization for championship peak-form comparisons.

Normalizes a competitor's historical cutting times to a target wood species,
block diameter, and baseline wood quality so the championship simulator can
compare career windows on a common scale without relying on retired local
prediction engines.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from config import data_req
from woodchopping.data.excel_io import load_wood_data
from woodchopping.data.validation import standardize_results_data

_DEFAULT_SCALING_EXPONENT = 1.4
_DIAMETER_TOLERANCE_MM = 10.0

_event_exponent_cache: Dict[str, float] = {}
_wood_hardness_cache: Optional[Dict[str, float]] = None
_species_exponent_cache: Dict[str, float] = {}


def calculate_performance_weight(
    result_date: Optional[datetime],
    reference_date: Optional[datetime] = None,
    half_life_days: int = 730,
) -> float:
    """Calculate exponential time-decay weight for a historical result."""
    if result_date is None or pd.isna(result_date):
        return 1.0

    if reference_date is None:
        reference_date = datetime.now()

    try:
        if isinstance(result_date, str):
            result_date = pd.to_datetime(result_date)
        if isinstance(reference_date, str):
            reference_date = pd.to_datetime(reference_date)

        days_old = (reference_date - result_date).days
        if days_old < 0:
            return 1.0

        return float(0.5 ** (days_old / half_life_days))
    except Exception as exc:
        print(f"Warning: Failed to calculate weight for date {result_date}: {exc}")
        return 1.0


def _scale_time_for_diameter(
    time_seconds: float,
    from_diameter: float,
    to_diameter: float,
    exponent: float = _DEFAULT_SCALING_EXPONENT,
) -> Tuple[float, str]:
    """Scale a cutting time from ``from_diameter`` to ``to_diameter``."""
    if abs(from_diameter - to_diameter) < _DIAMETER_TOLERANCE_MM:
        return time_seconds, ""

    factor = (to_diameter / from_diameter) ** exponent
    scaled_time = time_seconds * factor
    if abs(factor - 1.0) > 0.05:
        diameter_diff = abs(to_diameter - from_diameter)
        direction = "smaller" if to_diameter < from_diameter else "larger"
        warning = (
            f"Scaled from {from_diameter:.0f}mm to {to_diameter:.0f}mm ({direction}, {diameter_diff:.0f}mm difference)"
        )
    else:
        warning = ""
    return scaled_time, warning


def _calibrate_scaling_exponent(
    results_df: pd.DataFrame,
    event_code: str,
    min_samples: int = 5,
) -> Optional[float]:
    """Calibrate diameter scaling exponent from multi-diameter competitors."""
    if results_df is None or results_df.empty:
        return None

    event_data = results_df[results_df["event"] == event_code]
    if len(event_data) < min_samples:
        return None

    competitor_diameters = event_data.groupby("competitor_name")["size_mm"].nunique()
    multi_diameter = competitor_diameters[competitor_diameters >= 2].index
    if len(multi_diameter) == 0:
        return None

    exponents: List[float] = []
    for comp in multi_diameter:
        comp_data = event_data[event_data["competitor_name"] == comp]
        diameter_times = comp_data.groupby("size_mm")["raw_time"].mean()
        if len(diameter_times) < 2:
            continue

        diameters = sorted(diameter_times.index)
        for i in range(len(diameters)):
            for j in range(i + 1, len(diameters)):
                d1, d2 = diameters[i], diameters[j]
                t1, t2 = diameter_times[d1], diameter_times[d2]
                if t1 <= 0 or t2 <= 0:
                    continue
                diameter_ratio = d2 / d1
                if diameter_ratio <= 1.0:
                    continue
                exponent = float(np.log(t2 / t1) / np.log(diameter_ratio))
                if 0.5 <= exponent <= 3.0:
                    exponents.append(exponent)

    if len(exponents) < 3:
        return None
    return float(np.median(exponents))


def _get_event_scaling_exponent(results_df: Optional[pd.DataFrame], event_code: str) -> float:
    """Return a cached calibrated diameter scaling exponent for an event."""
    event_key = str(event_code).strip().upper()
    if event_key in _event_exponent_cache:
        return _event_exponent_cache[event_key]

    if results_df is None or results_df.empty:
        _event_exponent_cache[event_key] = _DEFAULT_SCALING_EXPONENT
        return _DEFAULT_SCALING_EXPONENT

    standardized, _ = standardize_results_data(results_df)
    exponent = _calibrate_scaling_exponent(standardized, event_key)
    if exponent is None:
        exponent = _DEFAULT_SCALING_EXPONENT

    _event_exponent_cache[event_key] = float(exponent)
    return float(exponent)


def _build_wood_hardness_index(wood_df: pd.DataFrame) -> Dict[str, float]:
    """Build a bounded composite hardness factor map (speciesID -> ~1.0)."""
    if wood_df is None or wood_df.empty:
        return {}

    numeric_cols = ["janka_hard", "spec_gravity", "crush_strength", "shear", "MOR", "MOE"]
    available = [c for c in numeric_cols if c in wood_df.columns]
    if not available:
        return {}

    df = wood_df.copy()
    for col in available:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    zcols = []
    for col in available:
        mean = df[col].mean()
        std = df[col].std()
        zcols.append((df[col] - mean) / std if std and std > 0 else pd.Series(0.0, index=df.index))

    composite = sum(zcols) / len(zcols)
    factor = (1.0 + (composite * 0.05)).clip(lower=0.85, upper=1.15)

    hardness_map: Dict[str, float] = {}
    if "speciesID" in df.columns:
        for idx, row in df.iterrows():
            code = str(row["speciesID"]).strip()
            if code:
                hardness_map[code] = float(factor.loc[idx])
    return hardness_map


def _get_species_hardness_factor(species_code: str, wood_df: Optional[pd.DataFrame] = None) -> float:
    """Return composite hardness factor for a species (defaults to 1.0)."""
    global _wood_hardness_cache
    if wood_df is None:
        wood_df = load_wood_data()

    if _wood_hardness_cache is None:
        _wood_hardness_cache = _build_wood_hardness_index(wood_df)

    return _wood_hardness_cache.get(str(species_code).strip(), 1.0)


def _calibrate_species_exponent(
    results_df: pd.DataFrame,
    wood_df: Optional[pd.DataFrame],
    event_code: str,
    min_species_samples: int = 5,
) -> float:
    """Calibrate species hardness normalization exponent from historical data."""
    cache_key = str(event_code).upper()
    if cache_key in _species_exponent_cache:
        return _species_exponent_cache[cache_key]

    if results_df is None or results_df.empty:
        _species_exponent_cache[cache_key] = 0.4
        return 0.4

    df = results_df[results_df["event"] == event_code].copy()
    if df.empty or "species" not in df.columns or "size_mm" not in df.columns:
        _species_exponent_cache[cache_key] = 0.4
        return 0.4

    wood_df = wood_df if wood_df is not None else load_wood_data()
    diameter_exp = _get_event_scaling_exponent(results_df, event_code)

    def _scale_to_standard(row):
        time_val = row.get("raw_time")
        size_val = row.get("size_mm")
        if pd.isna(time_val) or pd.isna(size_val):
            return np.nan
        scaled, _ = _scale_time_for_diameter(float(time_val), float(size_val), 300.0, exponent=diameter_exp)
        return scaled

    df["scaled_time"] = df.apply(_scale_to_standard, axis=1)
    grouped = df.groupby("species")["scaled_time"].agg(["median", "count"]).reset_index()
    grouped = grouped[grouped["count"] >= min_species_samples].copy()
    if grouped.empty:
        _species_exponent_cache[cache_key] = 0.4
        return 0.4

    grouped["hardness_factor"] = grouped["species"].apply(lambda s: _get_species_hardness_factor(s, wood_df))

    hardness = grouped["hardness_factor"].values.astype(float)
    times = grouped["median"].values.astype(float)
    counts = grouped["count"].values.astype(float)

    if np.any(hardness <= 0) or np.any(times <= 0):
        _species_exponent_cache[cache_key] = 0.4
        return 0.4

    log_h = np.log(hardness)
    log_t = np.log(times)
    if np.allclose(log_h, 0):
        _species_exponent_cache[cache_key] = 0.4
        return 0.4

    weights = counts / counts.sum() if counts.sum() > 0 else None
    best_exp = 0.4
    best_err = float("inf")
    for exp in np.arange(0.1, 2.51, 0.05):
        residuals = log_t - (exp * log_h)
        if weights is not None:
            log_k = float(np.average(residuals, weights=weights))
            pred = log_k + (exp * log_h)
            err = float(np.average(np.abs(log_t - pred), weights=weights))
        else:
            log_k = float(np.mean(residuals))
            pred = log_k + (exp * log_h)
            err = float(np.mean(np.abs(log_t - pred)))

        if err < best_err:
            best_err = err
            best_exp = float(exp)

    exponent = float(np.clip(best_exp, 0.1, 2.5))
    _species_exponent_cache[cache_key] = exponent
    return exponent


def normalize_time_to_target(
    time_val: float,
    hist_species: str,
    hist_diameter: Optional[float],
    target_species: str,
    target_diameter: Optional[float],
    event_code: str,
    wood_df: Optional[pd.DataFrame],
    results_df: Optional[pd.DataFrame] = None,
    quality: Optional[float] = None,
) -> Tuple[float, str]:
    """Normalize a historical cutting time to target species and diameter."""
    if time_val is None:
        return time_val, "no time"

    quality_val = int(quality) if quality is not None and not pd.isna(quality) else 5
    quality_val = max(1, min(10, quality_val))

    normalized = float(time_val)
    notes: List[str] = []

    if quality_val != 5:
        quality_factor = 1.0 + ((quality_val - 5) * 0.02)
        if quality_factor > 0:
            normalized = normalized / quality_factor
            notes.append(f"Quality normalized: {quality_val} -> 5")

    if hist_diameter and target_diameter and hist_diameter != target_diameter:
        exponent = _get_event_scaling_exponent(results_df, event_code)
        scaled_time, warning = _scale_time_for_diameter(
            float(time_val), float(hist_diameter), float(target_diameter), exponent=exponent
        )
        normalized = scaled_time
        if warning:
            notes.append(f"{warning} (exp {exponent:.2f})")

    hist_species_clean = str(hist_species).strip() if hist_species is not None and not pd.isna(hist_species) else ""
    target_species_clean = str(target_species).strip() if target_species is not None else ""

    if hist_species_clean and target_species_clean:
        hist_factor = _get_species_hardness_factor(hist_species_clean, wood_df)
        target_factor = _get_species_hardness_factor(target_species_clean, wood_df)
        if hist_factor > 0 and target_factor > 0 and hist_factor != target_factor:
            exponent = _calibrate_species_exponent(results_df=results_df, wood_df=wood_df, event_code=event_code)
            normalized = normalized * ((target_factor / hist_factor) ** exponent)
            notes.append(f"Species normalization: {hist_factor:.3f} -> {target_factor:.3f} (exp {exponent:.2f})")

    return normalized, "; ".join(notes)


def get_competitor_historical_times_normalized(
    competitor_name: str,
    species: str,
    diameter: float,
    event_code: str,
    results_df: pd.DataFrame,
    return_weights: bool = False,
    reference_date: Optional[datetime] = None,
    wood_df: Optional[pd.DataFrame] = None,
) -> Tuple[List, str, Dict[str, float]]:
    """Return competitor historical times normalized to target species/diameter."""
    if results_df is None or results_df.empty:
        return (
            [],
            "no data available",
            {"scaled": False, "max_diameter_diff": 0.0, "species_normalized": False},
        )

    results_df, _ = standardize_results_data(results_df)
    wood_df = wood_df if wood_df is not None else load_wood_data()

    name_match = (
        results_df["competitor_name"].astype(str).str.strip().str.lower() == str(competitor_name).strip().lower()
    )
    event_match = results_df["event"].astype(str).str.strip().str.upper() == event_code

    if species and "species" in results_df.columns:
        species_match = results_df["species"].astype(str).str.strip().str.lower() == str(species).strip().lower()
        matches = results_df[name_match & event_match & species_match]
        data_source = f"on {species} (exact match)"
    else:
        matches = results_df[name_match & event_match]
        data_source = "on various wood types"

    if matches.empty or len(matches) < data_req.MIN_HISTORICAL_TIMES:
        any_species = results_df[name_match & event_match]
        if not any_species.empty:
            matches = pd.concat([matches, any_species]).drop_duplicates()
            data_source = "mixed species (normalized)"

    data = []
    meta = {"scaled": False, "max_diameter_diff": 0.0, "species_normalized": False}

    for _, row in matches.iterrows():
        time_val = row.get("raw_time")
        if time_val is None or time_val <= 0:
            continue

        hist_species = row.get("species")
        hist_diameter = row.get("size_mm")
        hist_quality = row.get("quality", 5)

        normalized, _ = normalize_time_to_target(
            float(time_val),
            str(hist_species).strip(),
            float(hist_diameter) if hist_diameter is not None else None,
            str(species).strip(),
            float(diameter) if diameter is not None else None,
            event_code,
            wood_df,
            results_df=results_df,
            quality=hist_quality,
        )

        if hist_diameter is not None and diameter is not None:
            diff = abs(float(hist_diameter) - float(diameter))
            if diff > 0:
                meta["scaled"] = True
                meta["max_diameter_diff"] = max(meta["max_diameter_diff"], diff)

        if (
            hist_species is not None
            and not pd.isna(hist_species)
            and species
            and str(hist_species).strip().lower() != str(species).strip().lower()
        ):
            meta["species_normalized"] = True

        if return_weights:
            date = row.get("date")
            weight = calculate_performance_weight(date, reference_date)
            data.append((normalized, date, weight))
        else:
            data.append(normalized)

    if data:
        return data, data_source, meta

    return [], "no competitor history found", meta
