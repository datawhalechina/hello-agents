"""长文本压缩：ContextBuilder（GSSC，课程第 9 章）。

超过字符阈值时，把转写切成块，交给 ContextBuilder 做选择/结构化/压缩；
含决议、目标、预算等关键词的块优先保留（时间戳更新 + 关键词标记）。
"""

from datetime import datetime, timedelta

from hello_agents.context import ContextBuilder, ContextConfig, ContextPacket
from hello_agents.context.builder import count_tokens

KEYWORDS = ("决议：", "决议:", "目标", "预算", "不扩", "行动项", "必须", "风险")


def _split_blocks(text: str) -> list[str]:
    return [block.strip() for block in text.split("\n\n") if block.strip()]


def _is_key(block: str) -> bool:
    return _key_score(block) > 0


def _key_score(block: str) -> int:
    """关键词命中数越多，越可能是决议/关键段。"""
    return sum(1 for keyword in KEYWORDS if keyword in block)


def compress_transcript(
    transcript: str,
    max_chars: int = 800,
    max_tokens: int = 300,
) -> str:
    """超长转写用 GSSC 压缩；短文本原样返回。"""
    if len(transcript.strip()) <= max_chars:
        return transcript

    # 关键段优先（命中关键词越多越靠前），稳定排序保留原文顺序
    blocks = sorted(_split_blocks(transcript), key=lambda b: -_key_score(b))

    now = datetime.now()
    packets: list[ContextPacket] = []
    for block in blocks:
        packets.append(
            ContextPacket(
                content=block,
                timestamp=now if _is_key(block) else now - timedelta(hours=3),
                token_count=count_tokens(block),
                metadata={"type": "retrieval", "key": _is_key(block)},
            )
        )

    builder = ContextBuilder(
        config=ContextConfig(max_tokens=max_tokens, min_relevance=0.0)
    )
    return builder.build(
        user_query="提取会议议题、决议与行动项",
        additional_packets=packets,
    )
