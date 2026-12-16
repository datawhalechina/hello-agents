"""行动项字段规范化（AC-4）。

统一行动项为 task / owner / due / status 四个字段；
缺失或空白字段填「待确认」，不臆造负责人和日期。
"""

PENDING = "待确认"
FIELDS = ("task", "owner", "due", "status")


def normalize_action_items(items: list[dict]) -> list[dict]:
    """把原始行动项规范化为固定四字段；缺失/空白值填「待确认」。"""
    normalized: list[dict] = []
    for item in items:
        row: dict = {}
        for field in FIELDS:
            value = item.get(field)
            if isinstance(value, str):
                value = value.strip()
            if not value:
                value = PENDING
            row[field] = value
        normalized.append(row)
    return normalized
