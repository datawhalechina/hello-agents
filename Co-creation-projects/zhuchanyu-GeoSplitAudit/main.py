"""Command-line entry point for GeoSplitAudit."""
import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from audit import Manifest
from report import html_report
from workflow import run


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="检查遥感切片清单中的跨划分证据并生成隔离预演。")
    parser.add_argument("manifest", nargs="?", type=Path,
                        default=Path(__file__).parent / "examples" / "tiles.csv")
    parser.add_argument("--protocol", choices=["scene-independent", "same-scene-ok"],
                        default="scene-independent", help="默认要求场景独立")
    parser.add_argument("--mode", choices=["local", "live"], default="local")
    parser.add_argument("--out", type=Path, help="新的报告目录，默认在 runs 下按时间创建")
    args = parser.parse_args()
    out = args.out or Path("runs") / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    try:
        if out.exists():
            raise ValueError("输出目录已存在，请选用新目录或省略 --out。")
        manifest = Manifest.load(args.manifest)
        result, candidate = run(manifest, args.mode, args.protocol == "scene-independent")
        out.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=out.parent) as temporary:
            stage = Path(temporary) / "report"
            stage.mkdir()
            (stage / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            (stage / "report.html").write_text(html_report(result), encoding="utf-8")
            with (stage / "candidate.csv").open("w", encoding="utf-8-sig", newline="") as dest:
                writer = csv.DictWriter(dest, fieldnames=manifest.fields, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(candidate)
            stage.rename(out)
    except (ValueError, OSError, csv.Error) as e:
        parser.exit(2, f"无法完成审计：{e}\n")
    print(result["status"], f"· 建议隔离 {len(result['quarantine'])} 条 · {result['after_status']}")
    print((out / "report.html").resolve())


if __name__ == "__main__":
    main()
