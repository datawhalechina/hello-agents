"""Execute Notebook code cells in order as a lightweight CI validation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    notebook_path = ROOT / "main.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    assert notebook["nbformat"] == 4
    namespace = {"__name__": "__notebook__"}
    executed = 0
    for index, cell in enumerate(notebook["cells"], start=1):
        if cell["cell_type"] != "code":
            continue
        source = "".join(cell["source"])
        exec(compile(source, f"notebook-cell-{index}", "exec"), namespace)
        executed += 1
    print(f"Executed {executed} Notebook code cells successfully.")


if __name__ == "__main__":
    main()
