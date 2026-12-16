"""Evaluate discovery output against a small labeled synthetic dataset."""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def decision_of(row: dict[str, Any]) -> str:
    explicit = str(row.get("decision") or row.get("expected_decision") or "").strip().upper()
    if explicit:
        return explicit
    return "EXCLUDE" if str(row.get("exclusion_reason") or "").strip() else "PASS"


def safe_div(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def evaluate(labels: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> dict[str, Any]:
    label_map = {str(row["instagram_username"]).strip().lower(): row for row in labels}
    prediction_map = {str(row["instagram_username"]).strip().lower(): row for row in predictions}

    tp = fp = fn = tn = 0
    for username, expected_row in label_map.items():
        expected = decision_of(expected_row)
        predicted_row = prediction_map.get(username)
        predicted = decision_of(predicted_row) if predicted_row else "EXCLUDE"
        if expected == "PASS" and predicted == "PASS":
            tp += 1
        elif expected == "EXCLUDE" and predicted == "PASS":
            fp += 1
        elif expected == "PASS" and predicted == "EXCLUDE":
            fn += 1
        else:
            tn += 1

    precision = safe_div(tp, tp + fp)
    recall = safe_div(tp, tp + fn)
    f1 = safe_div(2 * precision * recall, precision + recall)
    accuracy = safe_div(tp + tn, tp + tn + fp + fn)

    key_fields = ["instagram_username", "followers", "niche", "email"]
    completeness = {
        field: safe_div(
            sum(1 for row in predictions if str(row.get(field) or "").strip()),
            len(predictions),
        )
        for field in key_fields
    }

    usernames = [str(row.get("instagram_username") or "").strip().lower() for row in predictions]
    duplicate_rate = safe_div(len(usernames) - len(set(usernames)), len(usernames))
    email_status = Counter(str(row.get("email_format_status") or "UNKNOWN") for row in predictions)
    invalid_nonempty_emails = sum(
        1
        for row in predictions
        if str(row.get("email") or "").strip() and not EMAIL_RE.match(str(row["email"]).strip())
    )

    return {
        "dataset_size": len(labels),
        "prediction_count": len(predictions),
        "confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "accuracy": round(accuracy, 4),
        "field_completeness": {key: round(value, 4) for key, value in completeness.items()},
        "duplicate_username_rate": round(duplicate_rate, 4),
        "email_format_status_counts": dict(email_status),
        "invalid_nonempty_email_count": invalid_nonempty_emails,
        "notes": [
            "仅使用合成数据评估，不代表真实平台表现。",
            "邮箱格式正确不代表邮箱真实存在或邮件可以送达。",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("outputs/evaluation.json"))
    args = parser.parse_args()

    result = evaluate(read_rows(args.labels), read_rows(args.predictions))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
