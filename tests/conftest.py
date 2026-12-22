"""The raw dataset is not in the repo. Without it, skip the tests that need it and say why."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pipeline import DB, ROOT

NEEDS_DB = {"test_pipeline.py", "test_report.py"}


def pytest_collection_modifyitems(items):
    if DB.exists() and (ROOT / "data/raw/orders.csv").exists():
        return
    skip = pytest.mark.skip(reason="The dataset or data/zippto.duckdb is missing. Put the dataset in data/raw and run src/pipeline.py first")
    for i in items:
        if i.path.name in NEEDS_DB:
            i.add_marker(skip)
