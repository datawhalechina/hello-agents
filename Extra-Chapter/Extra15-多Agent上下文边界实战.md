# 用一次派工和一次回执，理解多 Agent 的上下文边界

学完上下文工程和智能体通信协议后，可以把两个问题放在一起看。一个 Agent 能找到哪些历史？这些历史里，又有多少应该交给模型？

先拿一张纸，给下面这组事件画一张调用树。

1. 负责人 A 同时把成本估算交给 B，把风险分析交给 C。
2. A 收到 C 的结果，让 D 出一份预览。
3. A 收到 B 的结果，让 E 完成最终报告。D 还没交付。

画完后先预测一下，D 和 E 各自可以把谁列为直接的上下文来源？如果只看到一棵 A 带着四个子节点的树，你还答得出来吗？

## 一、在派工时记录候选来源

假设各分支只通过 A 交付结果，暂时忽略权限差异，也没有共享文件和消息旁路。

| 派工时刻 | A 已收到的结果 | 新调用的候选来源 |
|---|---|---|
| 派 B | 无 | A |
| 派 C | 无 | A |
| 派 D | C | A、C |
| 派 E | C、B | A、B、C |

最容易填错的是最后一格。D 比 E 先启动，A 派 E 时却还没有收到 D 的结果。把 D 加进 E 的上游，只能说明程序知道谁先启动。

**拓扑支持上游 Session 的渐进式披露。** D 先看到 A 和 C 的职责。如果预览只缺一条风险依据，就取回 C 的会话，按工单号查到那几行。

这里可以借用 Lamport 的 Happens-Before 关系。同一执行流内的事件有局部顺序，消息发送先于对应的接收，先后关系可以传递。因此，从 C 返回结果，到 A 收到结果，再到 A 派 D，存在一条信息可能经过的路径。

**候选来源表达信息有机会到达。** A 有没有采纳 C 的建议，D 要不要回读 C 的原文，仍需要看实际任务。

## 二、亲手写一个最小模型

在 Python 3 中运行下面这段代码。它只描述一个负责人、一个执行流和一次性返回结果。用调用编号做键，即使同一个 Agent 执行两轮也可以分别保存。

```python
events = [
    ("dispatch", "cost", "B"),
    ("dispatch", "risk", "C"),
    ("receive", "risk", "C"),
    ("dispatch", "preview", "D"),
    ("receive", "cost", "B"),
    ("dispatch", "final", "E"),
]

pending = {}
received = set()
candidates = {}
for kind, run, agent in events:
    if kind == "dispatch":
        assert run not in candidates
        candidates[run] = frozenset({"A"} | received)
        pending[run] = agent
    elif kind == "receive":
        assert pending.get(run) == agent
        received.add(pending.pop(run))
    else:
        raise ValueError(kind)

assert candidates["preview"] == {"A", "C"}
assert candidates["final"] == {"A", "B", "C"}
for run in ("preview", "final"):
    print(run, sorted(candidates[run]))
```

注意 `frozenset` 这一行。预览派出去时，我们保存了那一刻的集合。后来成本结果到达，之前的预览不应该凭空多出一个来源。

试着在派出 E 之前插入 `("receive", "preview", "D")`。最后一个断言应该失败，因为此时 D 已经交付了结果。修改预期值，再运行一次。现在把这条回执挪到派出 E 之后，观察哪些预期必须改回去。

## 三、把同一个问题放到跨会话环境里

最小模型假定所有事件已经按顺序放在同一张表里。独立运行的 Agent 各自维护 Session，首先得认出两端说的是哪一次派工。可以让调度入口传播 OpenTelemetry 调用上下文，接收方把调用标识与原生会话关联，派工方记录本地收到结果的顺序。消息传递和共享文件还需要携带能追溯到发布者的来源引用。

下面用我们参与开发的 [Bard](https://github.com/jobop/bard) 做一组可选的对照实验。先准备 Linux 开发环境、Go 1.23+、Node.js 22+、npm、Bash 和 OpenSSL 3。脚本会启动本机临时服务，请在隔离的开发环境运行。

```sh
git clone https://github.com/jobop/bard.git
cd bard
git checkout 300f31b
(cd plugins && npm ci)
bash samples/run.sh serial star join feedback
```

这组快速测试用固定会话样本和 OpenTelemetry SDK 事件，便于重复改变事件顺序。找到以下两行，左侧是当前会话，右侧是这次调用可发现的上游。

```text
direct join alice/join-preview <- alice/join-lead, bob/join-risk
direct join bob/join-consumer <- alice/join-cost, alice/join-lead, bob/join-risk
```

这里的 lead、cost、risk、preview、consumer 对应练习里的 A 到 E。第一次预览只多出风险分析，最终报告同时发现了成本和风险。再看复核场景的两行。

```text
direct feedback bob/feedback-author <- alice/feedback-lead
direct feedback bob/feedback-author <- alice/feedback-lead, alice/feedback-review
```

同一作者在第二轮才看到复核者。只用 Session ID 作为唯一查询条件，两轮会发生歧义。**实际系统需要能指明是哪一次调用。**

脚本还会保留内存归档服务，重启目录和两个端侧进程，清空消费端缓存并解除原文件绑定，再核对相同的关系。前缀为 `cold` 的输出来自这一步。四个场景在线和恢复后各检查 13 次调用。这个实验测的是来源发现与恢复行为，无法衡量模型回答质量。

## 四、把“发现、读取、使用”分开验收

回到审阅任务。即使目录里有三个来源，也可以先看角色描述，只下载风险分析文件，再按工单号定位其中几行。一次下载了多少字节、工具向模型返回多少内容、模型做出什么决定，需要分开记录。

还有一个容易忽略的时间边界。若 C 在交付后又写入十条记录，D 下载最新快照时可能读到这些新增内容。知道 C 属于候选来源，并不等于已经保存了 C 交付时那一刻的正文。严格回放需要留存对应的快照或记录边界。

**思考题**　假设 B 还没正式交付，但 D 已经通过一条带来源引用的消息收到了 B 的初步估算，上面的表应该改哪一行？

一种处理方式是先标出 D 接收消息的事件。如果消息在 D 开始执行之后才到达，保留派工时的候选集合，同时为 D 后续的读取增加这条显式来源。这样既能解释 D 为什么用到了 B 的材料，也保留了最初派工的事实。

[Lamport 原论文](https://doi.org/10.1145/359545.359563) · [OpenTelemetry 上下文传播](https://opentelemetry.io/docs/concepts/context-propagation/) · [实验事件定义](https://github.com/jobop/bard/blob/300f31b/samples/cases.mjs)
