"""Smoke tests for the retained public package surface."""

from __future__ import annotations

import importlib


def test_retained_public_packages_import_without_optional_services():
    for module_name in (
        "woodchopping",
        "woodchopping.data.history_normalization",
        "woodchopping.handicaps",
        "woodchopping.simulation",
        "woodchopping.strathmark_adapter",
    ):
        assert importlib.import_module(module_name) is not None
