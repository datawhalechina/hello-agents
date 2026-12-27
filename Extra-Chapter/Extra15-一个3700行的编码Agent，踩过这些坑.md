# 一个 3700 行的编码 Agent，踩过这些坑

> 学完 Hello-Agents 之后，我决定自己写一个编码 Agent。不是跟着教程再敲一遍 ReAct，而是写一个自己每天真的会拿来干活的东西——[sling](https://github.com/lywlywlywlywlyw/sling)，约 3700 行 Python，一个 agent 循环，九个工具，加一个终端界面。这篇文章不是教程，是写它的过程中踩过的坑、走错的排查方向、以及最后怎么修的记录。每一章都从一次真实的翻车开始。

---

## 目录

- [第一章：教程之外的墙，是开始用它那天撞上的](#第一章教程之外的墙是开始用它那天撞上的)
- [第二章：十个 TypeError，凶手不是我的代码](#第二章十个-typeerror凶手不是我的代码)
- [第三章：assistantassistant——一个字段是怎么把请求变成 400 的](#第三章assistantassistant一个字段是怎么把请求变成-400-的)
- [第四章：把 tool_call 和它的结果拆开的那一刀](#第四章把-tool_call-和它的结果拆开的那一刀)
- [第五章：/model 修了两次才修对](#第五章model-修了两次才修对)
- [第六章：权限不是弹窗，是四层判断加一张内联卡](#第六章权限不是弹窗是四层判断加一张内联卡)
- [第七章：64k 撞墙与六段交接书](#第七章64k-撞墙与六段交接书)
- [第八章：从踩坑记录里抽出来的八条](#第八章从踩坑记录里抽出来的八条)

---

# 第一章：教程之外的墙，是开始用它那天撞上的

先交代背景。教程里的 Agent 是这样的：一个 `for` 循环，模型决定调什么工具，程序执行，结果喂回去，再循环——三五十行就能跑通一个 demo。我当时觉得：懂了，全懂了。

问题出在我真的开始用它干活。第一天还行，第二天开始，连续撞上四类问题：换了个 OpenAI 兼容端点，流式输出时不时炸，而教程 demo 根本没用流式；长会话跑到一半上下文超限，教程里唯一的手段是把工具结果截短一点；网络抖一下整个任务中断重来，错误兜底只负责打印一句人话，不重试；模型想读 `.env`、想写工作区外的文件，拦着它的只有一个路径检查和一个危险命令黑名单。

每一处"教程里刻意省略"的东西，在真实使用里都变成了"必须补上"。这些省略在教学语境里是合理的——它们省掉的是工程，不是原理。但如果你想写一个自己每天用的 Agent，工程就是全部。于是有了 sling。下面这些坑，全部发生在补这些课的过程中，每一个都符合同一个模式：**教程里一行带过的话，工程上是一整章的课。**

---

# 第二章：十个 TypeError，凶手不是我的代码

第一个坑最冤：代码一行没改，测试炸了。跑 `uv run pytest`，收集阶段直接爆出十个 `TypeError`：

```
TypeError: unsupported operand type(s) for |: 'type' | 'NoneType'
```

十处，全是 `str | None` 这种类型注解。说来惭愧，我的第一反应还是去检查代码——可这些代码明明跑过，`str | None` 又是 Python 3.10+ 的基本语法，之前能跑的东西不会一夜之间变成坏语法。问题不在语法，在解释器。打印一下实际执行测试的 Python：

```
uv run python -c "import sys; print(sys.executable)"
```

结果指向的不是项目 `.venv`，而是本机的 Anaconda——Python 3.8。顺着查下去，真凶浮出来：sling 的 dev 依赖组里漏声明了 pytest。`uv run pytest` 在项目环境里找不到 pytest，就沿 PATH 静默兜底，找到的是全局装的老版 pytest（6.1.1），而它绑着 Anaconda 的 3.8 解释器。3.8 不认 `str | None`，收集阶段十个 TypeError，齐活。

这不是我的 bug，但它可怕在看起来就是我的 bug。报错长得像类型注解问题，你的第一反应是去改代码；而真正的凶手是 `uv` 的静默兜底机制——找不到命令不报错，悄悄给你换一个环境。**执行测试的解释器和项目的解释器不是同一个**，这类问题的一切表象都在误导你。

修复只有一行：dev 依赖组里补上 `pytest>=8.3`。但我给自己留了一条排查纪律，后来把它写进了 sling 源码的排查顺序里，放在第一位：**环境先于代码。** 报错先看解释器对不对、`uv run --locked` 带没带、命令是不是落到了 PATH 上别的工具——多数问题在前两步就结束。Agent 项目对环境的依赖比普通 Python 项目更重，你同时依赖 Python 版本、uv、API 端点、网关行为。出现怪象时，先假设环境变了，再假设代码错了；顺序反了，你会把好的代码改坏。

---

# 第三章：assistantassistant——一个字段是怎么把请求变成 400 的

这一章的标题没有打错，就是那个字符串。sling 支持任何 OpenAI 兼容端点，换到某个新网关（AMD Token Factory）之后，第一轮请求正常，只要发起工具调用，下一轮请求必报 400。报错信息指向历史消息格式非法，把 `messages` dump 出来看，每条 assistant 消息的 `role` 字段长这样：

```
"role": "assistantassistantassistant..."
```

"assistant" 重复了七八次，次数正好等于流式 chunk 的数量。我的代码里没有手动拼过 role——role 是 SDK 从流式响应里累积出来的。也就是说，**网关在每一个流式 chunk 里都带了 `role` 字段**，而 SDK 的流式累积逻辑是见字段就拼，于是每来一个 chunk 就多一个 "assistant"。第一次我试图在 SDK 层面解决，翻了一遍 openai-python 的参数，没有能关掉这个行为的开关——这是网关和 SDK 之间的组合问题，得在自己这层修。

"OpenAI 兼容"四个字，兼容程度是参差的。协议没有严格规定流式 chunk 里哪些字段只能出现一次，有的网关图省事，每个 chunk 都带全量字段，SDK 按标准写法累积，就中了招。这类问题在 Agent 系统里特别致命，因为它不在请求路径上，却在历史路径上：第一轮你根本看不出来；历史被污染后，第二轮才开始炸；而炸的位置（历史非法）离病根（流式累积）隔了一整轮。

修复放在了 `config.py` 的 `request_messages` 里——请求发出前按白名单修一遍 role 字段：

```python
def request_messages(self, messages: list) -> list:
    if self.provider != 'openai':
        return messages
    valid_roles = {'system', 'developer', 'user', 'assistant', 'tool', 'function'}
    return [
        {**{key: value for key, value in message.items()
           if key not in {'reasoning_content', 'annotations', 'parsed'}},
         # repair roles corrupted by stream accumulation (see agent.py)
         'role': message.get('role')
         if message.get('role') in valid_roles else 'assistant'}
        for message in messages
    ]
```

这是在**边界处归一化**：不信任上游任何一个环节的输出，历史进请求前过一遍自己的校验。对接外部协议时，在边界处做归一化，不要在业务代码里到处防御——一句"OpenAI 兼容端点"背后是几十种实现，把容错收拢到一个入口，比在十个地方各修各的强得多。

---

# 第四章：把 tool_call 和它的结果拆开的那一刀

这一章的两个坑病根相同：**messages 历史不是随便裁的列表，它有结构约束**。OpenAI 协议要求，assistant 消息带了 `tool_calls`，每个 `call.id` 就必须紧跟一条对应的 `tool` 消息。协议文档里轻描淡写的一句话，我先后付了两次学费。

第一刀是我自己下的。sling 的上下文压缩在每轮开头检查，prompt tokens 超过阈值就把旧历史压成摘要，第一版压缩很简单——保留 system 和最近几条，中间整段砍掉。然后它炸了，报错眼熟得很：orphaned tool message，下一轮 400。排查发现，切割点恰好落在一对消息中间：`assistant{tool_calls}` 随旧历史一起压掉了，它的 `role=tool` 结果消息却因为靠近切割线被留了下来。存根没了，结果就成了没人认领的孤儿。

第二刀是用户按的。模型一次可能发多个 tool_call，执行到一半用户按了 Ctrl-C，剩余的调用没有结果，这时历史里是：

```
assistant{tool_calls: [call_1, call_2]}
tool{tool_call_id: call_1, ...}
（call_2 呢？）
```

带着 `call_2` 的 assistant 消息在历史里，回复却永远不来，下一轮请求，400。两个坑，一个是我裁历史时亲手裁出来的，一个是中断被动留下的，病根是同一条协议约束：**tool_calls 和它的 tool 消息必须成对存在。**

两个修复，原则都是"让历史保持合法"。压缩这边，切割点向前回退——sling 的 `compact.py` 里就几行：

```python
def _get_cut(self, message: list, cfg = CONFIG) -> int:
    cut = len(message) - cfg.recent_keep
    while cut > 1 and message[cut]['role'] == 'tool':
        cut -= 1        # 回退到非 tool 角色，不把一对调用/结果拆开
    return cut
```

宁可多保留几条，也不把一对调用和结果拆开。中断这边，`agent.py` 的 `_fill_interrupted` 给每个没跑完的 tool_call 补一条占位的 tool 消息：

```python
def _fill_interrupted(self, tool_calls, cfg = CONFIG) -> None:
    done = [t['tool_call_id'] for t in self.message if t['role'] == 'tool']
    for tool_call in tool_calls:
        if tool_call.id not in done:
            self.message.append(
                {'role': 'tool', 'tool_call_id': tool_call.id,
                 'content': f'[intterupted]: the tool {tool_call.function.name} is intterupted'}
            )
```

注意是补占位，不是删调用——删掉 assistant 消息里的 tool_calls 同样破坏结构；而"补一个说明中断的结果"既合法，又让模型知道"这里被中断了"，它的反应通常很合理。

对历史做任何变换——压缩、截断、中断清理——之前，先列出历史结构的不变量，变换之后逐条验证。sling 的不变量就三条：每个 `tool_call_id` 有存根也有结果；role 合法（第三章的坑）；同轮内的消息顺序完整。后面所有历史操作都对着这三条写测试。

---

# 第五章：/model 修了两次才修对

这一章记录一件丢人的事：同一个 bug，我修了两遍。现象是 REPL 里用 `/model` 切换模型，显示切换成功，下一次请求还是用旧模型。排查后发现原因很直接：模型名的改动没有传导到正在构造的请求上。第一次的修复思路是"让改动只作用于后续请求"，改完测试全绿，提交（`1f11b67`），心满意足。

然后日常使用时又翻车了。这次不是"切了没生效"，而是切到了端点上根本不存在的模型名，报错发生在几轮对话之后——用户切了模型，接着问了个问题，拿到一个莫名其妙的 400。第一遍修复我只考虑了"改动何时生效"，没考虑"改的东西本身对不对"。

第二次修复（`d41d8cf`）做了两件事。其一，切模型时立刻对端点验证：`/model` 一敲，当场发一个最小请求，确认这个模型名在这个端点上存在，错了当场报，不给它活到几轮之后的机会。其二，会话改成惰性物化——排查过程中还发现 `/model` 操作会连带创建空会话文件，用户只是切个模型，磁盘上多了一个空会话，改成真正发消息时才物化。

同一时期还顺手修掉了第三个：`550ce5e`，TUI 的 worker 子进程里读不到 `sling login` 存下的凭证——凭证写在用户的 home 目录文件里，但 worker 启动时没有去把它应用进环境。修复是把凭证应用到子进程的环境变量里。

这三个 bug 放在一起看，我发现它们是同一类病：**状态活在一个你看不见的地方**——请求对象里、磁盘上、子进程的内存里。状态放在哪，哪里就是 bug 的温床；而这类 bug 的表象都一样："明明设置过了，为什么没生效。"交互式修改要当场验证，不要等下次使用时才爆雷；副作用的时机要显式，会话该不该此刻落盘是个决策，不是巧合；每个跨边界的对象——子进程、请求对象、落盘文件——都要问一遍：它需要的状态，能拿到吗？

---

# 第六章：权限不是弹窗，是四层判断加一张内联卡

sling 让模型直接跑命令、改文件，权限层是它的承重墙。这章讲两个坑，一个出在交互设计，一个出在评估顺序。

第一版权限确认用的是模态对话框：模型要跑命令，弹个框，用户按 y/n。用起来立刻不对劲——弹窗盖住了消息流。你看不到模型刚才干了什么、这条命令在它的任务里处在什么位置，你是在盲批；批完之后弹窗消失，命令的输出和上下文也都被挡在了框后面。修复是把确认改成**内联权限卡**：卡片嵌在消息流里，不遮挡任何上下文，`y`（允许）/ `a`（本会话总是允许）/ `n`（拒绝）三个快捷键，卡片上带参数预览——工具名加上截断到 60 字符的参数，让你在知道"它到底要跑什么"的前提下按键：

![内联权限卡：嵌在消息流里，带参数预览与 y/a/n 选项](images/Extra15-figures/inline.png)

第二个坑藏在评估顺序里。权限评估我最初想得很简单：一份 deny 名单、一份 allow 名单，deny 优先，然后问人。画完逻辑觉得不对：`git status` 在 allow 名单里，那 `git status C:\..` 呢？按"deny 优先，allow 兜底"，它会**静默放行**——allow 名单放行的是"命令的形状"，没有放行"参数里的任何东西"。

最终 `permissions.py` 的静态评估是四层，顺序即语义：Tier 1 是 deny 名单，无条件拒绝，缓存和 always 都压不住它；Tier 2 是出工作区启发，命中即强制问人，allow 名单也压不住；Tier 3 才轮到 allow 名单，只读形状静默放行；Tier 4 是工具默认，run_bash、run_sandbox、run_subagent 默认 ask。核心的判断函数不长，值得整段贴出来：

```python
def evaluate(name: str, args: Any, policy: ToolPolicy | None = None,
             risky: bool = False) -> str:
    """Return 'allow' | 'deny' | 'ask' for a tool call. Never throws: an
    evaluation failure must not crash the run, 'ask' is the safe answer."""
    try:
        if policy is None:
            policy = DEFAULT_POLICIES.get(name)
        if policy is None:
            return 'ask' if risky else 'allow'

        command = str(getattr(args, 'command', '') or '')

        # Tier 1: explicit deny
        if command and _matched(policy.deny_patterns, command):
            return 'deny'

        # Tier 2: outside-workspace heuristics force a prompt, allow lists
        # cannot skip them
        if command and any(r.search(command) for r in _OUTSIDE_RE):
            return 'ask'

        # Tier 3: known-safe shapes
        if command and _matched(policy.allow_patterns, command):
            return 'allow'

        # Tier 4: the tool's default
        if policy.default == 'allow':
            return 'allow'
        return 'ask' if (risky or policy.default == 'ask') else 'allow'
    except Exception:
        return 'ask'
```

两个刻意的设计藏在里面。Tier 2 放在 Tier 3 前面——放行清单永远不能压过越界怀疑。以及最后那个 `except Exception: return 'ask'`——评估函数永不抛异常，内部 try 包住，挂了就返回 ask：评估挂了就该问人，这是安全的失败方向。

权限层的另一课是**拒绝消息的质量决定模型的自愈速度**。模型没读过文件就 edit，拒绝，tag 是 `need_read`，模型知道该先 read；读过之后文件被外部改了，拒绝，tag 是 `stale`，模型知道要重新 read；内容类的拒绝把当前文件内容一起返回——这条对体验影响极大，模型不用再猜、不用再发一次 read，拿着返回的内容直接重试就过。拒绝不是终点，是一条带答案的路标：

![stale 拒绝与重试：tag 告诉模型原因，拒绝消息附带当前内容，模型一轮自愈](images/Extra15-figures/stale_edit_flow.png)

---

# 第七章：64k 撞墙与六段交接书

sling 是设计给日常使用的，长会话迟早撞上上下文窗口。压缩是 sling 里最大的一个子系统，这章讲它的三个设计决策——每一个都来自"压缩本身会引入新事故"的恐惧。

第一个决策是压什么、怎么切。压缩在每轮开头检查，prompt tokens 超过阈值才触发，压缩对象是"system 和最近 `recent_keep` 条之外的全部历史"，切割点回退到非 tool 角色消息——第四章刚交过学费，成对完整性优先。砍掉的历史不直接扔，落盘 `sling_history.jsonl` 备查：**压缩必须可回溯**，哪天发现模型"忘了"什么，你要能查到原始历史：

![上下文压缩全流程：切割点回退、落盘备查、六段交接书、失败原样保留](images/Extra15-figures/compaction_flow.png)

第二个决策是摘要长什么样。摘要由一个子请求生成，提示词规定**恰好六段**，多一段少一段都不行：

```text
Structure your response with exactly these six sections:

## 1. Original Goal        —— 用户最初要什么
## 2. Completed Steps      —— 做了什么，具体到路径和命令
## 3. Key Constraints & Discoveries —— 中途学到的、影响后续决策的事实
## 4. Current File State   —— 每个动过的文件的现状
## 5. Remaining TODOs      —— 还剩什么
## 6. Critical Data        —— 下一实例必须逐字拿到的值
```

为什么是六段、为什么写死？因为"自由发挥的摘要"每次结构都不一样，下游——也就是模型自己——没法可靠地从中找信息，固定结构是对抗摘要漂移的手段。更要紧的是第 6 段：压缩最容易弄丢的就是"逐字不能丢的东西"——一条安全约束、一个 token、一句用户原话。普通的摘要会把它们"概括"掉，而概括就是丢失。所以给它们专段：凡是下一实例必须逐字拿到的值，不许翻译、不许概括，原文搬进去。

第三个决策是压缩失败怎么办。摘要请求也是网络请求，会超时、会限流。第一反应是重试；重试失败呢？再试？这里我定的规则可能反直觉：**压缩失败就整段跳过，历史原样保留，宁可这一轮超限。** 代码里就是 `compact_content` 最后那个 except：

```python
try:
    response = retry_call(lambda: self._request_agent(client, user_prompt, cfg = cfg), cfg = cfg)
    ...  # 落盘历史 + 拼装压缩后的消息
except Exception as e:
    print(C.err(f'[compact content]: compact failed: ... skip this round'))
    return message          # 原样返回，宁可这轮超限
```

理由：压坏了比不压严重得多。不压，下一轮请求大不了报超长错误，历史还在；压坏——丢段、编造、六段缺三段——一个失真的摘要替换掉全部真实历史，模型从此带着错误的记忆干活，而且没人知道。**宁可失败得可见，不可成功得可疑。**

整个压缩子系统只有一条检验标准：另一个模型实例，只看这份摘要，能不能无缝接手这个任务。"无缝"的意思是，它知道目标（段 1）、进展（段 2）、约束（段 3）、现场（段 4）、欠账（段 5）、以及那些不能翻译、必须逐字传递的东西（段 6）。这条标准也让"压缩质量"从玄学变成可以抽查的事——随机抽几份交接书，假装自己是接手的模型，看看缺不缺信息。

---

# 第八章：从踩坑记录里抽出来的八条

写 sling 的坑，最后都进了仓库里的一个 `how-agentic-dev` skill 文件，每踩一个新坑就往"踩坑实录"里追加一条。下面这八条，是从那份记录里抽出来的，每条背后都有前文的一章撑腰。

**一、环境先于代码。** 第二章那十个 TypeError 教会我的：报错先核对解释器、核对 PATH、核对端点行为，最后才怀疑自己的代码。顺序反了，会改坏好代码。

**二、在边界处归一化，不在业务代码里到处防御。** 上游 SDK、网关、端点的实现参差不齐。容错收拢到一个入口做白名单清洗，业务代码只假设干净数据。

**三、历史是契约。** messages 列表带着协议级的不变量——tool_call 成对、role 合法、轮次完整——任何变换都要在变换前后逐条验证。

**四、状态放对地方，副作用的时机要显式。** "设置了没生效"类 bug，全是状态或时机藏在了看不见的地方。跨边界的对象——子进程、请求对象、落盘文件——逐个过问。

**五、放行清单压不住越界怀疑，评估失败的方向要安全。** 权限层的顺序就是语义：deny，越界怀疑，allow，默认。宁可多问人，不可静默放行。

**六、拒绝要带答案。** `need_read`、`stale` 这样的 tag，加上"把当前内容一起返回"，让每次拒绝变成模型自愈的一步台阶，而不是一堵墙。

**七、宁可失败得可见，不可成功得可疑。** 压缩失败就跳过：超限错误人人看得见，失真的摘要没人看得见。

**八、踩坑要沉淀成可检索的东西。** 这份踩坑实录帮我修问题的次数，已经超过了写它花的时间。坑这个东西，踩一次是代价，记下来才是资产。

## 写在最后

教程学完的时候，我以为 Agent 开发的难点是"看懂那个循环"。真正动手我才知道，循环只是一张纸的考试；剩下的三千多行，全是这张纸背后没有印出来的题：环境、协议、历史、状态、权限、压缩。

优秀的 Agent 不是让模型更自由的产物，而是把不确定性约束到最小的结果。我想补充的是：**约束不是一次性设计出来的，是每一次翻车之后长出来的。** 翻车记录越全，约束越贴合真实。

所以，如果你也在学完教程之后动手写自己的 Agent——把每一次翻车记下来，哪怕只有三行：现象、根因、修法。等你写完，那些记录会告诉你下一层该长什么。

---

*本文对应的项目：sling —— <https://github.com/lywlywlywlywlyw/sling>*
