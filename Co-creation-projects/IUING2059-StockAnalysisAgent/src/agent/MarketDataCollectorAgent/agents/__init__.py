# src/agent/MarketDataCollectorAgent/agents/__init__.py
"""
个股数据 Agent 包
对外暴露标准化接口，方便主 Agent 或外部直接调用。

说明：
- StockDataAgent 是主流程（MarketDataTool）依赖的核心类，只依赖 akshare / pandas 等基础库；
- STOCK_DATA_TOOL / build_main_agent 属于早期基于 LangChain / LangGraph 的独立演示入口，
  会额外导入 langchain-core、langchain-openai、langgraph。这里改为按需延迟导入，
  避免仅运行主入口（main.ipynb / StockAnalysisMaster）时被迫加载这些可选依赖。
"""

from .stock_data_agent import StockDataAgent, run_stock_data_agent

_LAZY_EXPORTS = {
    "STOCK_DATA_TOOL": ".stock_data_tool",
    "build_main_agent": ".main_agent",
}

# 定义 __all__ 明确公共接口
__all__ = [
    "StockDataAgent",       # 核心 Agent 类（有 run 方法）
    "run_stock_data_agent", # 兼容原函数
    "STOCK_DATA_TOOL",      # LangChain Tool 实例（可选，延迟导入）
    "build_main_agent",     # 主 Agent 构建函数（可选，延迟导入）
]


def __getattr__(name: str):
    """PEP 562：仅在被显式访问时才导入旧版 LangChain / LangGraph 相关导出。"""
    module_name = _LAZY_EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    module = importlib.import_module(module_name, __name__)
    return getattr(module, name)