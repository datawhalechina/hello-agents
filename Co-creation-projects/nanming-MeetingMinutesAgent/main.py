#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""会议纪要智能体入口（AC-9）。

用法：
    python main.py
    python main.py --transcript data/sample_meeting.md --output outputs/minutes.md
"""

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "src"))


def main() -> int:
    # 先加载项目内 .env，再尝试上级目录（harness 开发时根 .env 在上一级）
    load_dotenv(BASE / ".env")
    load_dotenv(BASE.parent / ".env")

    parser = argparse.ArgumentParser(description="会议纪要智能体")
    parser.add_argument(
        "--transcript", default=str(BASE / "data" / "sample_meeting.md")
    )
    parser.add_argument(
        "--store", default=str(BASE / "data" / "action_items.json")
    )
    parser.add_argument("--notes", default=str(BASE / "notes"))
    parser.add_argument(
        "--output", default=str(BASE / "outputs" / "minutes.md")
    )
    parser.add_argument("--max-chars", type=int, default=3000)
    parser.add_argument("--max-tokens", type=int, default=300)
    args = parser.parse_args()

    from meeting_minutes.pipeline import run_pipeline

    result = run_pipeline(
        args.transcript,
        args.store,
        args.notes,
        args.output,
        max_chars=args.max_chars,
        max_tokens=args.max_tokens,
    )

    issues = "；".join(result["review"]["issues"])
    print(f"✅ 纪要已生成：{result['output_path']}")
    print(f"审核：{result['review']['decision']}（{issues}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
