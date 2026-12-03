"""Parse campaign briefs without inventing missing campaign facts."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ecom_agent.models import CampaignBrief

_BULLET_RE = re.compile(r"^\s*-\s*([^:：]+)\s*[:：]\s*(.*)$")

_KEY_ALIASES = {
    "品牌名称": "brand name",
    "产品名称": "product name",
    "产品类别": "category",
    "核心卖点": "key selling points",
    "产品链接": "product link",
    "尺码": "sizes",
    "寄送范围": "shipping",
    "是否免费寄样": "free product",
    "希望制作的内容": "requested content",
    "交付时间": "deliverable window",
    "合作条件": "compensation",
    "备注": "notes",
}


def _read_bullets(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        match = _BULLET_RE.match(line)
        if match:
            label = match.group(1).strip()
            key = _KEY_ALIASES.get(label, label.casefold())
            values[key] = match.group(2).strip()
    return values


def _yes_no(value: str | None) -> bool:
    if value is None:
        return False
    text = value.strip().casefold()
    return text in {"yes", "true", "1", "是", "需要", "提供"} or text.startswith(("yes", "true", "是", "需要", "提供"))


def _list_value(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in re.split(r"[,，;；]", value) if part.strip()]


def load_campaign_brief(campaign_dir: str | Path) -> CampaignBrief:
    """Load structured JSON when present, otherwise parse explicit brief bullets.

    Missing optional facts stay ``None``.  The parser never assumes discounts,
    cash compensation, prior relationships, brand names, or performance claims.
    """

    directory = Path(campaign_dir)
    structured_path = directory / "campaign.json"
    if structured_path.exists():
        payload: dict[str, Any] = json.loads(structured_path.read_text(encoding="utf-8-sig"))
        payload.setdefault("campaign_id", directory.name)
        return CampaignBrief.model_validate(payload)

    brief_path = directory / "product_brief.md"
    if not brief_path.exists():
        raise FileNotFoundError(f"campaign brief not found: {brief_path}")
    bullets = _read_bullets(brief_path)
    product_name = bullets.get("product name")
    category = bullets.get("category")
    if not product_name or not category:
        raise ValueError("campaign brief must contain product name and category")

    shipping_parts = [
        value
        for key, value in (
            ("sizes", bullets.get("sizes")),
            ("shipping", bullets.get("shipping")),
        )
        if value
    ]
    compensation = bullets.get("compensation")
    collaboration_terms = compensation
    return CampaignBrief(
        campaign_id=directory.name,
        product_name=product_name,
        product_category=category,
        selling_points=_list_value(bullets.get("key selling points")),
        product_url=bullets.get("product link"),
        size_and_shipping="; ".join(shipping_parts) or None,
        free_sample=_yes_no(bullets.get("free product")),
        content_requirements=bullets.get("requested content"),
        collaboration_terms=collaboration_terms,
        expected_post_date=bullets.get("deliverable window"),
        brand_name=bullets.get("brand name"),
    )
