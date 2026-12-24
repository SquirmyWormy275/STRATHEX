"""Regression tests ensuring MainProgramV5_2 is safe to import."""

from __future__ import annotations

import importlib
import sys
import time

import pytest


def test_importing_main_program_has_no_interactive_or_io_side_effects(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda *_args, **_kwargs: pytest.fail("import called time.sleep"))
    monkeypatch.setattr("builtins.input", lambda *_args, **_kwargs: pytest.fail("import called input"))
    monkeypatch.setattr(
        "woodchopping.data.load_competitors_df",
        lambda *_args, **_kwargs: pytest.fail("import loaded operator workbook"),
    )
    monkeypatch.setattr(
        "woodchopping.ui.prediction_context.PredictionAuthorityStore",
        lambda *_args, **_kwargs: pytest.fail("import opened PredictionAuthorityStore"),
    )

    sys.modules.pop("MainProgramV5_2", None)
    try:
        module = importlib.import_module("MainProgramV5_2")
        assert callable(module.main)
        assert callable(module._initialize_runtime)
        assert callable(module.single_event_menu)
        assert callable(module.multi_event_tournament_menu)
    finally:
        sys.modules.pop("MainProgramV5_2", None)
