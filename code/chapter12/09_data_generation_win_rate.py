"""
第十二章示例9：Win Rate评估

对应文档：12.4.4 Win Rate评估

这个示例展示如何使用Win Rate评估生成的AIME题目质量。

评委随机交换两道题的展示顺序，评估器再把胜者映射回生成题或真题。
胜率、平局率和败率的分母都是实际对比次数。
"""

import sys
import os
import json

# 添加HelloAgents路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "HelloAgents"))

from dotenv import load_dotenv
from hello_agents import HelloAgentsLLM
from hello_agents.evaluation import WinRateEvaluator, AIDataset

load_dotenv()

# 1. 准备生成的题目数据
generated_problems = [
    {
        "problem_id": "generated_001",
        "problem": "Find the number of positive integers $n$ such that $n^2 + 19n + 92$ is a perfect square.",
        "answer": "0"  # 对正整数 n，原式严格位于 (n+9)^2 和 (n+10)^2 之间
    },
    {
        "problem_id": "generated_002",
        "problem": "In triangle $ABC$, $AB = 13$, $BC = 14$, and $CA = 15$. Find the area of the triangle.",
        "answer": "84"
    },
    {
        "problem_id": "generated_003",
        "problem": "How many positive integers less than 1000 are divisible by 7 but not by 11?",
        "answer": "130"  # 999 // 7 - 999 // 77
    }
]

# 2. 加载参考数据集（AIME真题）
print("="*60)
print("Win Rate评估")
print("="*60)

print("\n加载参考数据集...")
dataset = AIDataset(dataset_type="real", year=2025)
reference_problems = dataset.load()
print(f"✅ 已加载 {len(reference_problems)} 道AIME真题")

if not reference_problems:
    raise ValueError("未加载到 AIME 真题，请检查参考数据集。")

# 3. 创建 Win Rate 评估器
llm = HelloAgentsLLM(model="gpt-4o")
evaluator = WinRateEvaluator(llm=llm)

# 4. 当前版本对生成题目进行不放回抽样，每道题最多参与一次对比
results = evaluator.evaluate_win_rate(
    generated_problems=generated_problems,
    reference_problems=reference_problems,
    num_comparisons=len(generated_problems),
)

# 5. 显示评估结果
metrics = results["metrics"]
print(f"\nWin Rate: {metrics['win_rate']:.2%}")
print(f"Tie Rate: {metrics['tie_rate']:.2%}")
print(f"Loss Rate: {metrics['loss_rate']:.2%}")

print("\n详细统计:")
print(f"  总对比数: {metrics['total_comparisons']}")
print(f"  生成题目胜: {metrics['wins']}")
print(f"  平局: {metrics['ties']}")
print(f"  真题胜: {metrics['losses']}")

# 6. 解读结果
print(f"\n本次对比 {metrics['total_comparisons']} 次，结果仅用于演示。评估整体质量时请扩大样本并人工复核。")

# 7. 评委看到的 A/B 顺序是随机的，actual_winner 已还原为真实来源
print("\n对比详情（前5个）")
for i, comparison in enumerate(results["comparisons"][:5], 1):
    print(f"\n对比 {i}:")
    print(f"  题目 A ({comparison['actual_order']['A']}): {comparison['problem_a_id']}")
    print(f"  题目 B ({comparison['actual_order']['B']}): {comparison['problem_b_id']}")
    print(f"  结果: {comparison['actual_winner']}")
    print(f"  理由: {comparison['reason']}")

# 8. 保存评估结果
output_file = "./evaluation_results/win_rate_results.json"
os.makedirs(os.path.dirname(output_file), exist_ok=True)

with open(output_file, 'w', encoding='utf-8') as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print(f"\n✅ 评估结果已保存到 {output_file}")

# 示例：生成题、真题各胜一次，另有一次平局。实际输出随抽样和评委判断变化。
# Win Rate: 33.33%
# Tie Rate: 33.33%
# Loss Rate: 33.33%

