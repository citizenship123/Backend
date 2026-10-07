"""Every package the backend imports must be declared in requirements.txt.

A package that is only installed because another dependency happens to pull it
in disappears the day that dependency is removed. This guard exists because
exactly that happened to numpy, and a broad except hid the ImportError.
"""

import ast
import re
import sys
from importlib.metadata import packages_distributions
from pathlib import Path

BACKEND = Path(__file__).parents[1]

# Imported directly but owned by a declared package that always installs them.
PROVIDED_BY = {"botocore": "boto3"}


def _normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _declared_distributions() -> set[str]:
    declared = set()
    for line in (BACKEND / "requirements.txt").read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            declared.add(_normalize(re.split(r"[\[<>=!~ ;]", line, maxsplit=1)[0]))
    return declared


def _imported_modules() -> dict[str, str]:
    """Top-level third-party modules imported anywhere, including inside functions."""
    sources = [
        BACKEND / "main.py",
        *(BACKEND / "app").rglob("*.py"),
        *(BACKEND / "alembic").rglob("*.py"),
    ]
    local = {"app", "main", "alembic"}
    found: dict[str, str] = {}
    for source in sources:
        for node in ast.walk(ast.parse(source.read_text())):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            else:
                continue
            for name in names:
                top = name.split(".")[0]
                if top not in sys.stdlib_module_names and top not in local:
                    found.setdefault(top, str(source.relative_to(BACKEND)))
    return found


def test_every_imported_package_is_declared():
    declared = _declared_distributions()
    providers = packages_distributions()
    undeclared = {}
    for module, first_use in _imported_modules().items():
        owner = PROVIDED_BY.get(module)
        candidates = {owner} if owner else {_normalize(d) for d in providers.get(module, [])}
        if not candidates & declared:
            undeclared[module] = first_use
    assert not undeclared, f"imported but missing from requirements.txt: {undeclared}"


def test_guard_sees_imports_inside_functions():
    # numpy is imported lazily inside RAGService._rank_by_similarity.
    assert "numpy" in _imported_modules()
