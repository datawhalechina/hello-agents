"""Command-line entry point for the design document companion."""

from __future__ import annotations

import argparse
from pathlib import Path

from companion import DesignDocCompanion


def read_document(path: Path) -> str:
    """Read a non-empty UTF-8 Markdown document."""
    document = path.read_text(encoding="utf-8").strip()
    if not document:
        raise ValueError(f"文档为空：{path}")
    return document


def main() -> None:
    """Run the guide generation and interactive question loop."""
    parser = argparse.ArgumentParser(description="阅读技术设计文档并生成有原文依据的导读")
    parser.add_argument("document", type=Path, help="Markdown 文档路径")
    args = parser.parse_args()

    try:
        document = read_document(args.document)
        companion = DesignDocCompanion.from_helloagents()
    except (OSError, ValueError) as error:
        parser.error(str(error))

    print("正在生成导读……\n")
    print(companion.summarize(document))
    print("\n可以继续提问。输入 q 退出。")

    while True:
        try:
            question = input("\n你 > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已结束。")
            break

        if question.lower() in {"q", "quit", "exit"}:
            break
        if not question:
            continue

        print("\n助手 > ")
        print(companion.ask(document, question))


if __name__ == "__main__":
    main()
