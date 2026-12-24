"""Excel I/O functions for loading and saving woodchopping competition data."""

import os

# Import config
import sys
from datetime import date, datetime
from typing import Dict, Optional, Tuple

import pandas as pd
from openpyxl import Workbook
from strathmark.input_limits import bounded_workbook

from woodchopping.data.workbook_access import load_workbook, save_workbook

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from config import paths
from woodchopping.prediction_context import ensure_competition_id

# Canonical, git-tracked seed workbook. Used to restore a missing production
# workbook with its FULL schema instead of a partial stub.
_CANONICAL_SEED_FILENAME = "woodchopping_clean.xlsx"

# Header rows for auto-created sheets. Centralized so no code path can mint a
# workbook with the wrong (or a partial) schema. Results headers live with
# detect_results_sheet(), the single source of truth for that sheet.
COMPETITOR_HEADERS = ["CompetitorID", "Name", "Country", "State/Province", "Gender"]
WOOD_HEADERS = [
    "Scientific Name",
    "species",
    "speciesID",
    "country",
    "region",
    "janka_hard",
    "spec_gravity",
    "crush_strength",
    "shear",
    "MOR",
    "MOE",
]


def append_literal_row(sheet, values) -> None:
    """Write workbook data as values; roster and result text is never a formula."""
    sheet.append(values)
    for cell in sheet[sheet.max_row]:
        if isinstance(cell.value, str):
            cell.data_type = "s"


def _resolve_sheet_name(excel_path: str, desired_name: str) -> str:
    """Return the exact sheet name matching desired_name (case-insensitive)."""
    try:
        with pd.ExcelFile(bounded_workbook(excel_path)) as xl:
            for sheet in xl.sheet_names:
                if sheet.strip().lower() == desired_name.strip().lower():
                    return sheet
    except Exception:
        pass
    return desired_name


def ensure_workbook(excel_path: Optional[str] = None) -> str:
    """Ensure the production workbook exists with its FULL schema.

    A missing workbook is restored from the canonical, git-tracked
    ``woodchopping_clean.xlsx`` when available; otherwise a complete workbook
    with all required sheets (Wood, Competitor, Results) and correct headers is
    created. This NEVER produces a partial (e.g. Competitor-only) workbook, which
    would shadow the real data and break wood-species / results lookups.

    Intended for explicit write paths (e.g. adding a competitor). Read paths must
    not call this — a read should never create files.

    Args:
        excel_path: Target workbook path. Defaults to ``paths.EXCEL_FILE``.

    Returns:
        The resolved workbook path.
    """
    path = excel_path or paths.EXCEL_FILE
    if os.path.exists(path):
        return path

    seed = os.path.join(os.path.dirname(os.path.abspath(path)), _CANONICAL_SEED_FILENAME)
    if os.path.exists(seed):
        restored = load_workbook(seed)
        del restored._source_status
        try:
            save_workbook(restored, path)
        finally:
            restored.close()
        print(f"'{os.path.basename(path)}' was missing - restored full schema from '{_CANONICAL_SEED_FILENAME}'.")
        return path

    # No canonical seed available: build a COMPLETE, empty skeleton so no other
    # code path ever falls back to minting a partial workbook.
    wb = Workbook()
    if "Sheet" in wb.sheetnames:
        wb.remove(wb["Sheet"])
    wb.create_sheet(paths.WOOD_SHEET).append(WOOD_HEADERS)
    wb.create_sheet(paths.COMPETITOR_SHEET).append(COMPETITOR_HEADERS)
    detect_results_sheet(wb)  # single source of truth for Results headers
    save_workbook(wb, path)
    wb.close()
    print(
        f"'{os.path.basename(path)}' and '{_CANONICAL_SEED_FILENAME}' both missing - "
        "created an empty workbook with full schema (Wood/Competitor/Results)."
    )
    return path


def _display_names(names, identifiers):
    """Keep name-based legacy menus distinct without changing workbook identities."""
    values = names.astype(str).str.strip()
    duplicates = values.str.casefold().duplicated(keep=False)
    return values.where(~duplicates, values + " [" + identifiers.astype(str) + "]")


def get_competitor_id_name_mapping() -> Tuple[Dict[str, str], Dict[str, str]]:
    """
    Load competitor data and return bidirectional ID/name mapping dictionaries.

    Returns:
        Tuple of (id_to_name dict, name_to_id dict)
    """
    try:
        sheet_name = _resolve_sheet_name(paths.EXCEL_FILE, paths.COMPETITOR_SHEET)
        df = pd.read_excel(bounded_workbook(paths.EXCEL_FILE), sheet_name=sheet_name)

        if df.empty:
            return {}, {}

        df["Name"] = _display_names(df["Name"], df["CompetitorID"])
        id_to_name = {}
        name_to_id = {}

        for _, row in df.iterrows():
            comp_id = str(row.get("CompetitorID", "")).strip()
            name = str(row.get("Name", "")).strip()

            if comp_id and name:
                id_to_name[comp_id] = name
                name_to_id[name.lower()] = comp_id

        return id_to_name, name_to_id

    except Exception as e:
        print(f"Error loading competitor ID/name mapping: {e}")
        return {}, {}


def load_competitors_df() -> pd.DataFrame:
    """
    Load the competitor roster from Excel into a DataFrame.

    Returns:
        DataFrame with competitor information (name, country, ID, state, gender)
    """
    try:
        sheet_name = _resolve_sheet_name(paths.EXCEL_FILE, paths.COMPETITOR_SHEET)
        df = pd.read_excel(bounded_workbook(paths.EXCEL_FILE), sheet_name=sheet_name)

        # Standardize column names
        column_mapping = {
            "Name": "competitor_name",
            "Country": "competitor_country",
            "CompetitorID": "competitor_id",
            "State/Province": "state_province",
            "Gender": "gender",
        }
        df = df.rename(columns=column_mapping)
        if not df.empty and "competitor_id" in df:
            df["competitor_name"] = _display_names(df["competitor_name"], df["competitor_id"])

        if df.empty:
            print("No competitors found in Excel. Please add competitors first.")
            return pd.DataFrame(columns=["competitor_name", "competitor_country"])

        print(f"Roster loaded successfully from Excel. Found {len(df)} competitors.")
        return df

    except FileNotFoundError:
        # A read must NEVER create the workbook. The old behavior silently minted
        # a partial Competitor-only stub here, which shadowed the real data and
        # broke wood-species / results lookups. Fail loudly with a restore hint;
        # explicit write paths use ensure_workbook() to (re)create it correctly.
        print(
            f"Excel workbook '{paths.EXCEL_FILE}' not found. "
            f"Restore it (e.g. copy from '{_CANONICAL_SEED_FILENAME}') or add a competitor to create it."
        )
        return pd.DataFrame(columns=["competitor_name", "competitor_country"])
    except Exception as e:
        print(f"Error loading roster from Excel: {e}")
        print(f"Looking for sheet: {paths.COMPETITOR_SHEET}")
        return pd.DataFrame(columns=["competitor_name", "competitor_country"])


def load_wood_data() -> pd.DataFrame:
    """
    Load wood species data from Excel into a DataFrame.

    Returns:
        DataFrame with wood properties (species, multiplier, janka, etc.)
    """
    try:
        sheet_name = _resolve_sheet_name(paths.EXCEL_FILE, paths.WOOD_SHEET)
        df = pd.read_excel(bounded_workbook(paths.EXCEL_FILE), sheet_name=sheet_name)
        # Drop unnamed columns from Excel artifacts
        df = df.loc[:, [c for c in df.columns if not str(c).startswith("Unnamed")]].copy()
        df.columns = [str(c).strip() for c in df.columns]

        # Coerce numeric wood property columns
        numeric_cols = ["janka_hard", "spec_gravity", "crush_strength", "shear", "MOR", "MOE"]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
                if df[col].isna().any():
                    median_val = df[col].median()
                    if pd.notna(median_val):
                        df[col] = df[col].fillna(median_val)

        if "speciesID" in df.columns:
            df["speciesID"] = df["speciesID"].astype(str).str.strip()

        return df
    except Exception as e:
        print(f"Error loading wood data: {e}")
        return pd.DataFrame(columns=["species", "multiplier"])


# Cache for species name lookups to avoid repeated Excel reads
_species_cache = {}


def get_species_name_from_code(species_code: str) -> str:
    """
    Convert species code (e.g., 'S01') to species name (e.g., 'Eastern White Pine').

    Uses caching to avoid repeated Excel reads.

    Args:
        species_code: Species code like 'S01', 'S02', etc.

    Returns:
        str: Species name, or the code itself if not found
    """
    # Check cache first
    if species_code in _species_cache:
        return _species_cache[species_code]

    try:
        sheet_name = _resolve_sheet_name(paths.EXCEL_FILE, paths.WOOD_SHEET)
        wood_df = pd.read_excel(bounded_workbook(paths.EXCEL_FILE), sheet_name=sheet_name)

        if "speciesID" in wood_df.columns and "species" in wood_df.columns:
            # Build cache for all species
            for _, row in wood_df.iterrows():
                code = row["speciesID"]
                name = row["species"]
                if pd.notna(code) and pd.notna(name):
                    _species_cache[code] = name

            # Return from cache if found
            if species_code in _species_cache:
                return _species_cache[species_code]

        # Fallback: return the code itself and cache it
        _species_cache[species_code] = species_code
        return species_code

    except Exception as e:
        print(f"Error looking up species name: {e}")
        # Cache the fallback value
        _species_cache[species_code] = species_code
        return species_code


def load_results_df() -> pd.DataFrame:
    """
    Load the Results sheet as a DataFrame with competitor names (not IDs).

    Returns:
        DataFrame with historical results including competitor names
    """
    try:
        # Read raw results
        sheet_name = _resolve_sheet_name(paths.EXCEL_FILE, paths.RESULTS_SHEET)
        df = pd.read_excel(bounded_workbook(paths.EXCEL_FILE), sheet_name=sheet_name)

        if df.empty:
            print("No results found in Excel.")
            return pd.DataFrame()

        # Get ID to name mapping
        id_to_name, _ = get_competitor_id_name_mapping()

        # Map column names (Phase 5: Added FinishPosition for stacking ensemble)
        column_mapping = {
            "CompetitorID": "competitor_id",
            "Event": "event",
            "Time (seconds)": "raw_time",
            "Size (mm)": "size_mm",
            "Species Code": "species",
            "Date": "date",
            "Date (optional)": "date",
            "Quality": "quality",
            "HeatID": "heat_id",
            "FinishPosition": "finish_position",  # NEW: Nullable field for stacking ensemble
        }
        df = df.rename(columns=column_mapping)

        # Flexible normalization for variant headers (case-insensitive)
        if "size_mm" not in df.columns:
            for col in df.columns:
                col_lower = str(col).strip().lower()
                if "diameter" in col_lower or ("size" in col_lower and "mm" in col_lower):
                    df = df.rename(columns={col: "size_mm"})
                    break
        if "raw_time" not in df.columns:
            for col in df.columns:
                col_lower = str(col).strip().lower()
                if "time" in col_lower and "date" not in col_lower:
                    df = df.rename(columns={col: "raw_time"})
                    break
        if "event" not in df.columns:
            for col in df.columns:
                col_lower = str(col).strip().lower()
                if "event" in col_lower:
                    df = df.rename(columns={col: "event"})
                    break
        if "species" not in df.columns:
            for col in df.columns:
                col_lower = str(col).strip().lower()
                if "species" in col_lower:
                    df = df.rename(columns={col: "species"})
                    break
        if "competitor_id" not in df.columns and "competitor_name" not in df.columns:
            for col in df.columns:
                col_lower = str(col).strip().lower()
                if "competitor" in col_lower and "id" in col_lower:
                    df = df.rename(columns={col: "competitor_id"})
                    break
                if col_lower in {"name", "competitor", "competitor name"}:
                    df = df.rename(columns={col: "competitor_name"})
                    break

        # Phase 5: Handle FinishPosition field (backward compatible - nullable)
        if "finish_position" in df.columns:
            df["finish_position"] = pd.to_numeric(df["finish_position"], errors="coerce")
            # NaN values indicate no finish position recorded (backward compatible)
        else:
            # Add column if missing (backward compatibility)
            df["finish_position"] = pd.NA

        # Convert IDs to names
        if "competitor_id" in df.columns and "competitor_name" not in df.columns:
            df["competitor_name"] = df["competitor_id"].apply(lambda x: id_to_name.get(str(x).strip(), f"Unknown_{x}"))

        # Parse dates to datetime objects (critical for time-decay weighting)
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            # Note: errors='coerce' converts invalid/missing dates to NaT (Not a Time)
            # This maintains backward compatibility with results that have no dates

        # Coerce quality to numeric (non-numeric values become NaN)
        if "quality" in df.columns:
            df["quality"] = pd.to_numeric(df["quality"], errors="coerce")

        # CRITICAL FIX: Normalize event codes to uppercase (fix UH/uh and SB/sb inconsistency)
        # This bug caused separate baselines for uppercase vs lowercase event codes
        if "event" in df.columns:
            df["event"] = df["event"].str.upper()

        return df

    except FileNotFoundError:
        print(f"Results sheet not found in '{paths.EXCEL_FILE}'.")
        return pd.DataFrame()
    except Exception as e:
        print(f"Error loading results: {e}")
        return pd.DataFrame()


def detect_results_sheet(wb: Workbook):
    """
    Return the Results sheet from workbook; create it with proper headers if missing.

    Args:
        wb: openpyxl Workbook object

    Returns:
        Results worksheet
    """
    if paths.RESULTS_SHEET in wb.sheetnames:
        return wb[paths.RESULTS_SHEET]
    else:
        # Create Results sheet with proper headers
        ws = wb.create_sheet(paths.RESULTS_SHEET)
        ws.append(
            [
                "CompetitorID",
                "Event",
                "Time (seconds)",
                "Size (mm)",
                "Species Code",
                "Quality",
                "HeatID",
                "Date",
            ]
        )
        print(f"Created '{paths.RESULTS_SHEET}' sheet with headers.")
        return ws


def save_time_to_results(
    event: str,
    name: str,
    species: str,
    size: float,
    quality: int,
    time: float,
    heat_id: str,
    timestamp: str,
) -> None:
    """
    Save a single time entry to the results sheet.

    Args:
        event: Event code (SB or UH)
        name: Competitor name
        species: Wood species code
        size: Diameter in mm
        quality: Wood quality (1-10)
        time: Time in seconds
        heat_id: Heat identifier
        timestamp: Date/time string
    """
    _, name_to_id = get_competitor_id_name_mapping()

    competitor_id = name_to_id.get(name.lower())
    if not competitor_id:
        print(f"Warning: Could not find ID for {name}")
        return

    # Normalize event code to uppercase
    event = event.upper() if event else event

    try:
        wb = load_workbook(paths.EXCEL_FILE)
        ws = detect_results_sheet(wb)

        append_literal_row(ws, [competitor_id, event, time, size, species, quality, heat_id, timestamp])

        save_workbook(wb, paths.EXCEL_FILE)
        wb.close()

    except Exception as e:
        print(f"Error saving time to results: {e}")


def _result_store_context(
    tournament_state: Optional[Dict],
    event_name: Optional[str],
    heat_id: str,
) -> Tuple[str, Optional[date]]:
    """Return a stable competition ID and actual event date for ResultStore."""
    state = tournament_state if tournament_state is not None else {}
    label = event_name or state.get("event_name") or state.get("tournament_name") or heat_id or "event"
    raw_date = state.get("tournament_date") or state.get("date") or state.get("prediction_as_of")
    result_date = None
    if raw_date:
        try:
            result_date = date.fromisoformat(str(raw_date).strip()[:10])
        except ValueError:
            result_date = None
    if tournament_state is not None:
        competition_id = ensure_competition_id(state)
    else:
        date_key = result_date.isoformat() if result_date else "unknown"
        label_key = "-".join("".join(char if char.isalnum() else " " for char in str(label)).split()) or "event"
        competition_id = f"strathex:{date_key}:{label_key}"[:128]
    return competition_id, result_date


def _bound_competitor_ids(tournament_state, round_object, heat_assignment_df, names, live_mapping):
    """Retain reviewed field identities; a later workbook edit cannot rebind a name."""
    state = tournament_state or {}
    field = state
    for event in state.get("events", []):
        if any(item is round_object or item == round_object for item in event.get("rounds", [])):
            field = event
            break
    frame = field.get("all_competitors_df")
    if frame is None:
        frame = heat_assignment_df
    expected = {}
    if frame is not None and hasattr(frame, "iterrows"):
        for _, row in frame.iterrows():
            name = str(row.get("competitor_name", row.get("Name", ""))).strip().lower()
            identity = row.get("competitor_id", row.get("CompetitorID"))
            if name and identity is not None and not pd.isna(identity) and str(identity).strip():
                expected[name] = str(identity).strip()
    for row in (round_object or {}).get("handicap_results", []):
        name = str(row.get("name", "")).strip().lower()
        identity = row.get("local_competitor_id", row.get("competitor_id"))
        if name and identity:
            if name in expected and expected[name] != str(identity):
                raise ValueError("Reviewed field contains conflicting competitor identities")
            expected[name] = str(identity)
    bound = {}
    for name in names:
        key = str(name).strip().lower()
        identity = expected.get(key)
        if identity is None:
            if field.get("mark_approval") or state.get("prediction_authority_ref"):
                raise ValueError("Reviewed competitor identity is missing; reload and review the field")
            identity = live_mapping.get(key)
        if not identity or live_mapping.get(key) != identity:
            raise ValueError("Workbook competitor identities changed; reload and review the field before recording")
        bound[key] = identity
    return bound


def _workbook_name_mapping(workbook):
    sheet = next(item for item in workbook if item.title.strip().lower() == paths.COMPETITOR_SHEET.lower())
    values = list(sheet.values)
    frame = pd.DataFrame(values[1:], columns=values[0])
    names = _display_names(frame["Name"], frame["CompetitorID"])
    return {str(name).strip().lower(): str(identity).strip() for name, identity in zip(names, frame["CompetitorID"])}


def _normalize_result_header(header: str) -> str:
    """Normalize supported Results-sheet header aliases to canonical record keys."""
    raw = str(header).strip()
    lower = raw.lower()
    if lower == "competitorid" or ("competitor" in lower and "id" in lower):
        return "CompetitorID"
    if lower == "event" or "event" in lower:
        return "Event"
    if lower == "time (seconds)" or ("time" in lower and "date" not in lower):
        return "Time (seconds)"
    if lower == "size (mm)" or "diameter" in lower or ("size" in lower and "mm" in lower):
        return "Size (mm)"
    if lower == "species code" or "species" in lower:
        return "Species Code"
    if lower in {"date", "date (optional)"} or "date" in lower:
        return "Date"
    if lower == "quality":
        return "Quality"
    if lower in {"heatid", "heat id"}:
        return "HeatID"
    if lower == "round":
        return "Round"
    if lower in {"finishposition", "finish position"}:
        return "FinishPosition"
    return raw


def append_results_to_excel(
    heat_assignment_df, wood_selection, round_object=None, tournament_state=None, event_name=None
):
    """
    Append heat results to Excel Results sheet.

    Supports both legacy single-heat system, single-event tournaments, and multi-event tournaments.

    Args:
        heat_assignment_df (DataFrame): LEGACY - competitors in heat (for backward compatibility)
        wood_selection (dict): Wood characteristics (species, size_mm, quality, event)
        round_object (dict): NEW - Round object from tournament system (optional)
        tournament_state (dict): NEW - Tournament state for single-event context (optional)
        event_name (str): NEW - Event name for multi-event tournaments (optional)

    Returns:
        bool: True when a valid placement was recorded (and any requested Excel
        write succeeded); False when validation or the canonical write failed.
    """
    from woodchopping.data.workbook_guard import _restore_round_state, _snapshot_round_state

    round_snapshot = _snapshot_round_state(round_object)
    if tournament_state is not None and "prediction_authority_ref" in tournament_state:
        from woodchopping.ui.official_eligibility import require_official_eligibility

        try:
            require_official_eligibility(tournament_state)
        except ValueError as error:
            print(f"[BLOCKED] {error}")
            return False

    # Determine if using new tournament system or legacy single-heat system
    if round_object is not None:
        # NEW TOURNAMENT SYSTEM
        competitors_list = round_object["competitors"]
        round_name = round_object["round_name"]
    else:
        # LEGACY SINGLE-HEAT SYSTEM
        if heat_assignment_df is None or heat_assignment_df.empty:
            print("No competitors in heat assignment.")
            return False
        competitors_list = heat_assignment_df["competitor_name"].tolist()
        round_name = None

    event_code = wood_selection.get("event")
    # Normalize event code to uppercase
    if event_code:
        event_code = event_code.upper()
    if event_code not in ("SB", "UH"):
        print("Event not selected. Use Wood Menu -> Select event (SB/UH) or Main Menu option 3.")
        return False

    species = wood_selection.get("species")
    size_mm = wood_selection.get("size_mm")
    quality = wood_selection.get("quality")

    # Generate HeatID
    if round_object and (tournament_state or event_name):
        # NEW: Use round name and tournament/event context
        if event_name:
            # Multi-event tournament: use provided event_name
            evt_name = event_name
        elif tournament_state:
            # Single-event tournament: get from tournament_state
            evt_name = tournament_state.get("event_name", "Event")
        else:
            evt_name = "Event"

        heat_id = f"{event_code}-{evt_name}-{round_name}".replace(" ", "-")
    else:
        # LEGACY: Prompt for Heat ID
        heat_id = input("Enter a Heat ID (e.g., SB-01-Qual or any short label): ").strip()
        if not heat_id:
            heat_id = f"{event_code}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

    competition_id, result_date = _result_store_context(tournament_state, event_name, heat_id)

    # Get ID/name mapping
    _, name_to_id = get_competitor_id_name_mapping()
    try:
        name_to_id = _bound_competitor_ids(
            tournament_state, round_object, heat_assignment_df, competitors_list, name_to_id
        )
    except ValueError as error:
        print(f"[BLOCKED] {error}")
        return False

    rows_to_write = []
    times_collected = {}

    def _build_mark_map() -> Dict[str, int]:
        if round_object and round_object.get("handicap_results"):
            return {r.get("name"): r.get("mark") for r in round_object["handicap_results"]}
        if heat_assignment_df is not None and not heat_assignment_df.empty:
            if "competitor_name" in heat_assignment_df.columns and "mark" in heat_assignment_df.columns:
                return dict(zip(heat_assignment_df["competitor_name"], heat_assignment_df["mark"]))
        return {}

    def _collect_finish_order() -> Dict[str, int]:
        print("\n" + "=" * 70)
        print("RECORD FINISH ORDER")
        print("=" * 70)
        print("Enter the finish position for each competitor (1 = finished first, 2 = second, etc.)")
        print("This is based on when they physically severed their block (handicap delays included)\n")
        finish_order_local = {}
        for name in competitors_list:
            while True:
                pos_str = input(f"  Finish position for {name}: ").strip()
                try:
                    position = int(pos_str)
                    if position < 1:
                        print("    Position must be 1 or greater")
                        continue
                    finish_order_local[name] = position
                    break
                except ValueError:
                    print("    Invalid position; please enter a number")
        return finish_order_local

    def _collect_times(require_all: bool) -> Dict[str, float]:
        print("\n" + "=" * 70)
        print("RECORD CUTTING TIMES")
        print("=" * 70)
        print("Enter the raw cutting time for each competitor (from their mark to block severed)")
        if not require_all:
            print("Press Enter to skip a competitor")
        print("Type 'edit' after entry to adjust a time by name")
        print("")
        times_local = {}
        for name in competitors_list:
            while True:
                s = input(f"  Cutting time for {name}: ").strip()
                if s.lower() == "edit":
                    if not times_local:
                        print("    No times entered yet.")
                        continue
                    _edit_times(times_local)
                    continue
                if s == "":
                    if require_all:
                        print("    Time is required for time-only mode.")
                        continue
                    break
                try:
                    times_local[name] = float(s)
                    break
                except ValueError:
                    print("    Invalid time; please enter a number.")
            if s == "" and not require_all:
                continue
        return times_local

    def _edit_times(times_local: Dict[str, float]) -> None:
        print("\nEdit a time (press Enter to stop).")
        while True:
            name = input("  Competitor name to edit: ").strip()
            if name == "":
                break
            matched = [n for n in times_local.keys() if n.lower() == name.lower()]
            if not matched:
                print("    Name not found in entered times.")
                continue
            target = matched[0]
            while True:
                s = input(f"  New time for {target}: ").strip()
                try:
                    times_local[target] = float(s)
                    print(f"    Updated {target} to {times_local[target]:.2f}s")
                    break
                except ValueError:
                    print("    Invalid time; please enter a number.")

    def _compute_finish_order_from_times(times_local: Dict[str, float]) -> Dict[str, int]:
        mark_map = _build_mark_map()
        if not mark_map:
            print("Note: No handicap marks found; placings based on raw times.")
        finish_times = []
        for name, time_val in times_local.items():
            mark = mark_map.get(name)
            finish_time = time_val if mark is None else (time_val + float(mark))
            finish_times.append((name, finish_time))
        finish_times.sort(key=lambda x: x[1])
        return {name: idx + 1 for idx, (name, _) in enumerate(finish_times)}

    print("\n" + "=" * 70)
    print("RECORD RESULTS")
    print("=" * 70)
    print("Choose how to enter results:")
    print("1) Placings only (fastest)")
    print("2) Times only (auto-calc placings from handicap + time)")
    print("3) Placings + times")
    choice = input("Selection (1/2/3): ").strip()

    if choice == "1":
        finish_order = _collect_finish_order()
        if round_object is not None:
            if "finish_order" not in round_object:
                round_object["finish_order"] = {}
            round_object["finish_order"].update(finish_order)
        print("\nPlacings recorded. No times saved to Excel.")
        return True

    if choice == "2":
        times_collected = _collect_times(require_all=True)
        finish_order = _compute_finish_order_from_times(times_collected)
        if round_object is not None:
            if "finish_order" not in round_object:
                round_object["finish_order"] = {}
            round_object["finish_order"].update(finish_order)
        if round_object is not None:
            if "actual_results" not in round_object:
                round_object["actual_results"] = {}
            round_object["actual_results"].update(times_collected)
    else:
        finish_order = _collect_finish_order()
        if round_object is not None:
            if "finish_order" not in round_object:
                round_object["finish_order"] = {}
            round_object["finish_order"].update(finish_order)
        times_collected = _collect_times(require_all=False)
        if round_object is not None and times_collected:
            if "actual_results" not in round_object:
                round_object["actual_results"] = {}
            round_object["actual_results"].update(times_collected)

    if not times_collected:
        print("\nNo cutting times recorded. Finish order saved; nothing written to Excel.")
        return True

    # Prepare rows for Excel and update round_object
    timestamp = datetime.now().isoformat(timespec="seconds")

    for name, time_val in times_collected.items():
        competitor_id = name_to_id[str(name).strip().lower()]

        rows_to_write.append(
            {
                "CompetitorID": competitor_id,
                "Event": event_code,
                "Time (seconds)": time_val,
                "Size (mm)": size_mm,
                "Species Code": species,
                "Quality": quality,
                "HeatID": heat_id,
                "Date": timestamp,
                "Round": round_name or "",
            }
        )

        # Store in round_object if using tournament system
        if round_object is not None:
            if "actual_results" not in round_object:
                round_object["actual_results"] = {}
            round_object["actual_results"][name] = time_val
            if "finish_order" not in round_object:
                round_object["finish_order"] = {}
            round_object["finish_order"][name] = finish_order.get(name, 999)

    if not rows_to_write:
        print("No results to write.")
        return False

    try:
        # Load or create workbook
        ensure_workbook(paths.EXCEL_FILE)
        wb = load_workbook(paths.EXCEL_FILE)
        live_mapping = _workbook_name_mapping(wb)
        if any(live_mapping.get(name) != identity for name, identity in name_to_id.items()):
            wb.close()
            raise ValueError("Workbook competitor identities changed during result entry; nothing was written")

        ws = detect_results_sheet(wb)

        canonical_headers = [
            "CompetitorID",
            "Event",
            "Time (seconds)",
            "Size (mm)",
            "Species Code",
            "Quality",
            "HeatID",
            "Date",
        ]
        # Ensure header exists with Excel column names
        if ws.max_row == 0:
            ws.append(canonical_headers)
            headers = canonical_headers
        else:
            headers = [str(cell.value).strip() if cell.value is not None else "" for cell in ws[1]]
            if not any(headers):
                headers = canonical_headers

        # Write values aligned by normalized header name so legacy schemas with extra,
        # reordered, or aliased columns (e.g., Time, Diameter (mm), Date (optional), Round)
        # never silently drop values or suffer positional mismatch.
        for record in rows_to_write:
            append_literal_row(
                ws,
                [record.get(_normalize_result_header(col), record.get(col, "")) for col in headers],
            )

        save_workbook(wb, paths.EXCEL_FILE)
        wb.close()
        print("Results appended to Excel successfully.")

        # Dual-write to STRATHMARK ResultStore (persists results for improving future predictions)
        try:
            from woodchopping.data.store_registry import get_store as _get_store

            _store = _get_store()
            if _store is not None:
                from woodchopping.strathmark_adapter import record_round_results as _record_rr

                if round_object is not None:
                    _record_rr(
                        round_object,
                        {
                            "species": species,
                            "size_mm": size_mm,
                            "quality": quality,
                            "event": event_code,
                        },
                        _store,
                        competition_id=competition_id,
                        result_date=result_date,
                    )
                else:
                    # Legacy single-heat mode: write each time directly
                    for _name, _time in times_collected.items():
                        try:
                            _store.record_result(
                                competitor_name=str(_name),
                                event_code=str(event_code),
                                time_seconds=float(_time),
                                species=str(species),
                                diameter_mm=float(size_mm),
                                quality=int(quality),
                                heat_id=str(heat_id),
                                competition_id=competition_id,
                                result_date=result_date,
                            )
                        except Exception:
                            pass
        except Exception:
            pass  # Store write failure must never break the main Excel save flow

        # NEW: Update round status if using tournament system
        if round_object is not None:
            round_object["status"] = "in_progress"  # Mark as in progress (not completed until advancers selected)

        return True

    except Exception as e:
        _restore_round_state(round_object, round_snapshot)
        print(f"Error appending results: {e}")
        return False
