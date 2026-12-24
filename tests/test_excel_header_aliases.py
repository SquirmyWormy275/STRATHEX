"""Regression tests for header-alias normalization in append_results_to_excel."""

from __future__ import annotations

from types import SimpleNamespace

import pandas as pd
from openpyxl import Workbook, load_workbook

from config import paths
from woodchopping.data import excel_io


def test_append_results_to_excel_normalizes_header_aliases(tmp_path, monkeypatch):
    workbook_path = tmp_path / "alias_results.xlsx"
    wb = Workbook()
    ws_comp = wb.active
    ws_comp.title = paths.COMPETITOR_SHEET
    ws_comp.append(["CompetitorID", "Name", "Country", "State/Province", "Gender", "Region"])
    ws_comp.append(["C001", "Alice Chopper", "USA", "MT", "F", "West"])

    ws_wood = wb.create_sheet(paths.WOOD_SHEET)
    ws_wood.append(["species", "speciesID"])
    ws_wood.append(["Eastern White Pine", "S01"])

    ws_res = wb.create_sheet(paths.RESULTS_SHEET)
    ws_res.append(["CompetitorID", "Event", "Time", "Diameter (mm)", "Species", "Date (optional)", "Round"])
    wb.save(workbook_path)
    wb.close()

    patched_paths = SimpleNamespace(
        EXCEL_FILE=str(workbook_path),
        COMPETITOR_SHEET=paths.COMPETITOR_SHEET,
        RESULTS_SHEET=paths.RESULTS_SHEET,
        WOOD_SHEET=paths.WOOD_SHEET,
    )
    answers = iter(["HEAT-1", "3", "1", "28.4"])
    monkeypatch.setattr(excel_io, "paths", patched_paths)
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers))

    heat_df = pd.DataFrame([{"competitor_name": "Alice Chopper", "mark": 3}])
    wood = {"species": "S01", "size_mm": 300, "quality": 5, "event": "SB"}
    round_obj = {
        "round_name": "Heat 1",
        "competitors": ["Alice Chopper"],
    }

    assert excel_io.append_results_to_excel(heat_df, wood, round_object=round_obj) is True

    reloaded = load_workbook(workbook_path)
    try:
        rows = list(reloaded[paths.RESULTS_SHEET].iter_rows(values_only=True))
    finally:
        reloaded.close()

    assert len(rows) == 2
    written = dict(zip(rows[0], rows[1]))
    assert written["CompetitorID"] == "C001"
    assert written["Event"] == "SB"
    assert written["Time"] == 28.4
    assert written["Diameter (mm)"] == 300
    assert written["Species"] == "S01"
    assert written["Date (optional)"] != ""
    assert written["Round"] == "Heat 1"
