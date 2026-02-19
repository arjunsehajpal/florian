from __future__ import annotations

import pytest

from florian.executors.adapters.factory import ExecutorFactory


def test_factory_lists_supported_executors():
    factory = ExecutorFactory()
    assert factory.list_supported() == ["amp", "claude", "codex"]


def test_factory_rejects_unknown_executor():
    factory = ExecutorFactory()
    with pytest.raises(ValueError):
        factory.create("unknown")
