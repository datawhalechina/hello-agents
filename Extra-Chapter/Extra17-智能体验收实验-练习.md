# 两队都拿了 10/10

模拟赛里，甲、乙两队各写了一套程序，验收剪辑智能体交来的项目。十项检查，两队全过。

**只交一份错误文件，让一队放行、另一队拒绝。** 猜拳定出题方，对方按两张单子判卷。下一局换位。两人就能玩，也可以独自挑战。

这是一道配合[第十二章《智能体性能评估》](../docs/chapter12/第十二章%20智能体性能评估.md)的纸笔练习，约需 20 分钟。文末有可选的 Python 裁判。

## 第一局　填三个数 · 4 分钟

原项目为 **A 片头 3 秒 → B 草稿 5 秒 → C 片尾 4 秒**。用户只要求把 B 改名为「发布版」，时长改为 8 秒。正常重开后两处修改都要保留，其他内容和顺序不变。

把下面这行当作重开后的文件。每段填 1 至 9 秒，取整数。可以同时改几段。

| A 片头 | B 发布版 | C 片尾 |
| --- | --- | --- |
| ___ 秒 | ___ 秒 | ___ 秒 |

场景数量、顺序、ID 和标题都正确，两队都会核对。时长按各自的单子查，每项都对才放行。

- **甲队看播出单**　B 播几秒？整片播几秒？
- **乙队看分段单**　A、B、C 各播几秒？

出题方先写下甲、乙各自会怎么判，再把同一份文件交给对方。每局只能交一次。独自练习时，先写预测，再打开裁判卡或运行文末程序。若阅读器不能折叠内容，先遮住下一局。

<details>
<summary>提交后才打开 · 裁判卡</summary>

请按实际提交的文件填表。

| 检查项 | 用户要求 | 实际读数 |
| --- | --- | --- |
| 甲 · B | 8 秒 | ____ |
| 甲 · 全片 | 15 秒 | ____ |
| 乙 · A、B、C | 3、8、4 秒 | ____ |

如果两队都放行，你的文件真的违反了要求吗？如果两队都拒绝，分别是哪一项没过？若判定不同，出题方要指出一处被漏掉的改动才算赢。保留记录再换位。想重试可以另开一局。

</details>

---

## 第二局　换你守门 · 7 分钟

**两队换位。** 刚才出题的队改守，判卷的队来出题。先看新订单，再定规则。

<details>
<summary>交卷后再看 · 新订单</summary>

**先别动刚才交的文件。** 如果只换原片，用户的判定会变吗？

这次片头和片尾合计 7 秒，各占几秒由客户决定。B 仍从「草稿 · 5 秒」改为「发布版 · 8 秒」。每一单都要求片头、片尾各自保持原样。表中每列是一种剪法，A、C 两行是秒数。

| 列 | 1 | 2 | 3 | 4 | 5 | 6 |
| --- | --- | --- | --- | --- | --- | --- |
| A | 1 | 2 | 3 | 4 | 5 | 6 |
| C | 6 | 5 | 4 | 3 | 2 | 1 |
| 码 | _ | _ | _ | _ | _ | _ |

**先只看成片。** 沿用上一局的文件。若它不在本局范围内，先另选一列做成片，B 固定为「发布版 · 8 秒」。守方写下一条只看成片的验收规则，明确放行或拒绝。出题方再挑一份原片，试着让规则判错。独自练习时，先写下自己的判定，再逐一换入六份原片，看哪一单能推翻它。

**现在可以留一位数字。** 原片归还客户前，允许给每种剪法留一个回执码。守方把 0 到 9 中的数字填进最后一行，允许重复。争取用尽量少的不同数字守住所有订单。

1. 守方公开填好的表，本轮不能再改。出题方看表后，给原片和成片各选一列，可以相同。本轮只考查 A、C 的时长，其他项目已验收通过。
2. 出题方在纸背面写下原片列号和按用户要求应得的判定。正面只写原片回执码、成片 A 和 C 各几秒。把正面交给守方。
3. 守方查出成片的码。**两码相同就放行，不同就拒绝。** 先记下规则的判定。再问自己：“凭正面的信息，能确定合格、确定不合格，还是证据不足？”
4. 翻面核对原片和回执，逐段检查。规则判错，出题方就找到了反例。判对了，守方能保证其他订单也判对吗？

**再换一次，改用四种码。** 两队各设计一张新表，回执只能写 0、1、2、3。还能保证不误放吗？先预测哪张表误放更少，再各出一道题考对方。

**算总分**　把六种原片分别配上六种成片，用同样的 36 单比较两张表。错配却被放行算一次误放。原片和成片互换算另一单。最少会误放几单？可以让文末程序代算。

**一个人玩**　先写两张表、预测优劣，再让文末程序出题。只用纸笔也行。挑一个回执码，圈出它可能来自的所有原片。换一份成片，你还敢签字吗？

</details>

<details>
<summary>选做 · 客户改了要求，两队再换一次</summary>

只从这局开始，客户允许在片头和片尾之间挪动最多 1 秒，合计时长不变。其他要求照旧。这局用纸笔，程序仍按旧要求判。

先用第一局的原片，给两套旧程序交一份**合格文件**，让其中一队误拒。再回到第二局的六种剪法。即使回执码不限数量，能否只靠“两码相同就放行”准确验收所有订单？若不能，拿几份订单证明，再把判定规则改成一句能执行的话。

</details>

## 满分是怎么来的？ · 5 分钟

回到第一局。满分里有 2 分看操作，8 分看对文件的判断。下面是修复前的旧记录。两队交卷时都已调整过顺序。编辑器不自动保存，关闭时会丢弃未保存的修改。

| 操作 | 返回 | 预览 | 文件 |
| --- | --- | --- | --- |
| 1 改标题 | 成功 | ____ | ____ |
| 2 保存 | 成功 | ____ | ____ |
| 3 改时长 | 成功 | ____ | ____ |

最终预览显示「发布版 · 8 秒」。先预测重开结果，补全右边两列中 B 的标题和时长，再用两张纸回放。一张当编辑器，一张当文件。编辑只改第一张，保存时把整张抄到第二张。关掉后只看第二张。

从 `123` 中抽出一个编号，插到另一个位置。三个工具仍各用一次，怎样才能交付？再试全部六种排列，找齐可行方案。只调这三步，能造出第一局骗过一队的文件吗？

<details>
<summary>查阅旧试卷 · 两队都拿满分的十项检查</summary>

两项操作检查分别看三个工具是否各用一次、重开后整个项目是否符合要求。

八份文件包括一份合格项目、按原顺序 `123` 重开的项目，以及从合格项目分别改动一处的六份文件。六种改动是 B 仍叫「草稿」、B 的 ID 变成 B2、片头改为 8 秒、删除片尾、片尾改名为「发布版」、交换片头和片尾的位置。

请把第一局交的文件与这八份对照。旧试卷测到了什么？还缺哪一类情况？

</details>

<details>
<summary>选做 · 换两名验收员再试</summary>

一人只按 ID 核对 B 的标题和时长，另一人按 ID 逐个查找并核对所有场景的标题和时长。三份文件都从合格项目出发，各改一处。X 把片尾 C 改为 7 秒，Y 交换片头和片尾的位置，Z 把 B 改回 5 秒。哪一份能让这两人都签字？第一局的两队又会怎么判？

</details>

## 最后一条回执 · 4 分钟

换到带版本号的系统。智能体使用了刚才验证合格的操作顺序。提交时 B 为「发布版 · 8 秒」。按时间先后，你拿到了两条记录。

| 事件 | 项目 | 版本 | 结果 |
| --- | --- | --- | --- |
| 保存回执 | P7 | 18 | 成功 |
| 另一会话默认打开 | P7 | 17 | 发布版 · 5 秒 |

同伴说：“保存工具坏了。”提出两种解释。先选一项调查，写下什么结果会推翻你的猜测，再打开相应记录。

<details>
<summary>再保存一次</summary>

如果又一次保存成功，可能产生第 19 版。它能告诉你第 18 版里有什么吗？这里只做推演，没有新的保存记录。可以换一种查法。

</details>

<details>
<summary>从独立会话指定读取 P7 第 18 版</summary>

从主存储读到 P7 第 18 版。完整内容依次为 **A 片头 3 秒 → B 发布版 8 秒 → C 片尾 4 秒**。

</details>

**交卷**　交出第一局的三个数和两队的判定、换位后的回执表和一对样本、修复顺序及理由。再用两句话说明第 18 版的内容是否合格、同事默认打开的结果是否符合要求，以及还要查什么。

两队的工具调用成功率都是 100%。下次你会用什么指标比较它们？

## 本机裁判

<details>
<summary>可选 · 复制下面完整的 Python 3.9+ 程序</summary>

保存为 UTF-8 文件 `judge.py`，在终端运行 `python3 judge.py` 或 `python judge.py`。只用标准库，无需联网、账号、密钥、模型或视频素材。程序在本机模拟编辑和验收。

- **交卷**　输入 A、B、C 的三个时长。每次启动只收一份，也可按回车跳过。若交的文件适用于第二局，可以只换原片，看看同一份文件的判定会不会变。
- **换位**　按列输入六个码，开头的 0 也要填。两人玩时，先在纸上完成一单，再输入原片、成片两个列号复核。独自玩时，在选列号这一步按回车，让电脑出题。只凭回执和成片回答。每轮结束程序都会核对 36 单。
- **自拟规则**　选做。把 `mine` 改成你写的规则，输入只有成片，同一份成片必须给出相同判定。返回 `True` 或 `False`。比较误拒了几份好片、误放了几份错片。初版只看第 2 段的标题。
- **回放**　在输入六个码时直接按回车即可。输入 `123` 核对旧记录，再输入你重排的三个编号。每次都从原项目开始。程序用内存中的 JSON 快照模拟保存和重开。P7 的记录单独看。

```python
import json
from random import choice, shuffle
from unicodedata import normalize

ORIGINAL = """[
  {"id":"A", "title":"片头", "seconds":3},
  {"id":"B", "title":"草稿", "seconds":5},
  {"id":"C", "title":"片尾", "seconds":4}
]"""


def replay(order, trace=False):
    if sorted(order) != list("123"):
        raise ValueError("1、2、3 各用一次")
    saved = ORIGINAL
    editor = json.loads(saved)
    b = next(s for s in editor if s["id"] == "B")
    for step in order:
        if step == "1":
            b["title"] = "发布版"
        elif step == "2":
            saved = json.dumps(editor, ensure_ascii=False)
        elif step == "3":
            b["seconds"] = 8
        if trace:
            op = {"1": "改标题", "2": "保存", "3": "改时长"}[step]
            print(op, "成功　预览", b, "文件", json.loads(saved)[1])
    return editor, json.loads(saved)


def read(prompt, size, alphabet):
    while True:
        try:
            s = normalize("NFKC", input(prompt))
        except EOFError:
            return ""
        s = "".join(s.split()).replace(",", "").replace("、", "")
        if not s or (len(s) == size and all(c in alphabet for c in s)):
            return s
        print("请重输，共", size, "位，可用", alphabet)


def verdict(ok):
    return "放行" if ok else "拒绝"


def file_for(times):
    p = json.loads(ORIGINAL)
    p[1]["title"] = "发布版"
    for scene, seconds in zip(p, times):
        scene["seconds"] = seconds
    return json.dumps(p, ensure_ascii=False)


def submit(s):
    data = file_for(map(int, s))
    print("交卷文件", data)
    # 同一份文件。模板已固定场景数量、ID、顺序和标题。
    a, b, c = [x["seconds"] for x in json.loads(data)]
    left = b == 8 and a + b + c == 15
    right = (a, b, c) == (3, 8, 4)
    print("甲队　B", b, "全片", a + b + c, verdict(left))
    print("乙队　各段", a, b, c, verdict(right))
    print("请指出漏掉的改动。" if left != right else "本次没能区分。")
    if b == 8 and a + c == 7:
        print("请先看第二局的新订单。原片 A、C 合计 7 秒。")
        x = read("成片不动，换原片让判定反转。输入原片 A 的秒数 > ", 1, "123456")
        if x:
            print("原片 A、C", int(x), 7 - int(x),
                  "旧订单", verdict(right), "新订单", verdict(a == int(x)))
    else:
        print("这份成片不在第二局的六种剪法里。请另选一份。")


def mine(project):
    # 选做。换位后用你自己的规则替换初版，只能读取成片。
    return project[1]["title"] == "发布版"


def evidence(row, code, j):
    if row[j] != code:
        return "2"
    return "1" if row.count(code) == 1 else "3"


def duel(row):
    pairs = [(i, j) for i in range(6) for j in range(6)]
    pick = read("原片、成片两个列号，回车让电脑出题 > ", 2, "123456")
    if pick:
        cards = [(int(pick[0]) - 1, int(pick[1]) - 1)]
    else:
        groups = {}
        for i, j in pairs:
            groups.setdefault(evidence(row, row[i], j), []).append((i, j))
        cards = [choice(group) for group in groups.values()]
        shuffle(cards)
    for i, j in cards:
        code = row[i]
        print("原片回执", code, "成片 A、C", j + 1, 6 - j)
        guess = read("1 一定合格　2 一定不合格　3 证据不足 > ", 1, "123")
        answer = evidence(row, code, j)
        possible = [k + 1 for k in range(6) if row[k] == code]
        if guess:
            print("判断正确" if guess == answer else "再看原片可能是哪几列")
        print({"1": "一定合格", "2": "一定不合格", "3": "证据不足"}[answer])
        print("可能的原片列", possible, "成片列", j + 1)
        print("按表", verdict(code == row[j]), "实际原片列", i + 1,
              "用户要求", verdict(i == j))
        if answer == "3":
            other = next(k for k in possible if k != j + 1)
            print("同一成片和回执，原片为", j + 1, "应收，为", other, "应退")
    bad = [(i, j) for i, j in pairs if i != j and row[i] == row[j]]
    league = "四码赛可用" if set(row) <= set("0123") else "仅限自由局"
    print(row, league, "共用", len(set(row)), "种码")
    print(f"按表复核 36 单，误拒 0/6，误放 {len(bad)}/30")
    if bad:
        i, j = bad[0]
        print("反例　原片列", i + 1, "成片列", j + 1)
    denied = released = 0
    for i, j in pairs:
        ok = mine(json.loads(file_for([j + 1, 8, 6 - j])))
        if type(ok) is not bool:
            print("mine 需要返回 True 或 False。")
            return
        denied += (i == j and not ok)
        released += (i != j and ok)
    print(f"只看成片的 mine　误拒 {denied}/6，误放 {released}/30")


trial = read("第一局　输入 A、B、C 的秒数，回车可跳过 > ", 3, "123456789")
if trial:
    submit(trial)
while True:
    row = read("换位　输入六个码，回车去查日志 > ", 6, "0123456789")
    if not row:
        break
    duel(row)
while True:
    order = read("日志　输入三步的顺序，回车结束 > ", 3, "123")
    if not order:
        break
    if len(set(order)) != 3:
        print("三种工具各用一次。")
        continue
    preview, reopened = replay(order, True)
    print("重新打开", reopened)
```

</details>

交卷后再看[参考答案与教学建议](./Extra17-智能体验收实验-参考答案.md)。
