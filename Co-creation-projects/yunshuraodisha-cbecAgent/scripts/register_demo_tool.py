"""Register the bundled demo tool after running its tests and secret scan."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ecom_agent.tools.library import ToolLibrary


def main() -> None:
    library = ToolLibrary(ROOT / "tool_library")
    metadata = library.register_tool(
        name="text_metrics",
        description="统计文本的字符数、单词数、行数和去重单词数。",
        path="python_tools/text_metrics.py",
        inputs_schema={
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "characters": {"type": "integer"},
                "words": {"type": "integer"},
                "lines": {"type": "integer"},
                "unique_words": {"type": "integer"},
            },
            "required": ["characters", "words", "lines", "unique_words"],
        },
        dependencies=[],
        tags=["text", "metrics", "counting"],
        usage_notes="确定性、无副作用，可用于报告和评估。",
    )
    print(metadata)


if __name__ == "__main__":
    main()
