"""Self-contained Chinese HTML report; manifest values are always escaped."""
from html import escape

from audit import KEYS


def table(headers, rows):
    heading = "".join(f"<th scope='col'>{escape(cell)}</th>" for cell in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in row) +
                   "</tr>" for row in rows)
    return f"<div class='scroll'><table><thead><tr>{heading}</tr></thead><tbody>{body}</tbody></table></div>"


def html_report(r):
    groups = [g for f in r["rules"] for g in r["before"][f]]
    findings = table(["检查项", "证据值", "涉及样本及划分"], [
        [KEYS[g["field"]], g["value"],
         "、".join(m["sample_id"] + " (" + m["split"] + ")" for m in g["members"])]
        for g in groups]) if groups else "<p>在有记录的字段中未找到跨划分组。</p>"
    coverage = table(["检查项", "审计前有值样本", "隔离后有值样本", "隔离后冲突组"], [
        [KEYS[f], f'{r["available"][f]} / {r["rows"]}',
         f'{r["after_available"][f]} / {r["remaining"]}', len(r["after"][f])]
        for f in r["rules"]])
    repair = table(["建议隔离", "当前划分", "触发规则", "保留划分"], [
        [m["sample_id"], m["split"], KEYS[m["field"]], m["retained_split"]]
        for m in r["quarantine"]]) if r["quarantine"] else "<p>本次没有建议隔离的样本。</p>"
    trace = table(["角色", "动作", "决策来源"], [
        ["审计员" if t["role"] == "inspect" else "修复员",
         ("检查" if t["role"] == "inspect" else "模拟隔离") + KEYS[t["choice"]] +
         (f'，移出 {t["removed"]} 条' if "removed" in t else ""), t["source"]] for t in r["trace"]])
    policy = "要求场景独立" if r["independent"] else "允许同景，仅查内容指纹"
    mode = "本地确定性策略" if r["mode"] == "local" else "模型决策（异常时规则接管）"
    return f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GeoSplitAudit · 划分审计报告</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f0f3ee;color:#162f32;font:16px/1.65 Inter,"Microsoft YaHei",sans-serif}}
main{{max-width:1040px;margin:32px auto;padding:0 22px}}header,section{{background:#fff;border:1px solid #c5d2cd;padding:22px 28px;margin:0 0 14px}}
header{{background:#103c3e;color:#fff;border-top:5px solid #c2dc6e}}header p{{color:#d5e1dd}}
h1{{font-size:clamp(26px,4vw,42px);line-height:1.2;margin:12px 0}}h2{{font-size:20px;margin:0 0 12px}}
p{{margin:10px 0}}.stats{{display:flex;gap:32px;flex-wrap:wrap;margin-top:22px}}.stats b{{font:600 32px/1.2 Inter,sans-serif;color:#d8ed9b;display:block}}
table{{border-collapse:collapse;width:100%;text-align:left;font-size:14px}}th,td{{padding:10px;border-bottom:1px solid #dfe7e3;vertical-align:top;overflow-wrap:anywhere}}
th{{background:#edf3ee}}.scroll{{overflow-x:auto}}summary{{cursor:pointer;font-weight:bold}}@media print{{body{{background:white}}main{{margin:0;max-width:none}}tr{{break-inside:avoid}}}}
</style><main><header><div>GeoSplitAudit · 遥感数据集划分审计</div><h1>{r['status']}</h1>
<p>{policy} · {mode} · 划分 {' / '.join(r['splits'])}</p>
<div class="stats"><div><b>{r['rows']}</b>输入样本</div><div><b>{len(groups)}</b>跨划分证据组</div>
<div><b>{len(r['quarantine'])}</b>建议隔离样本</div></div></header>
<section><h2>跨划分证据</h2>{findings}<p>每行是一组证据。同一样本可能出现在多组中。相同指纹提示内容重复，同景切片是否违规取决于评估协议。</p></section>
<section><h2>隔离预演与复查</h2>{repair}<p>隔离后保留 {r['remaining']} 条，复查结果为「{r['after_status']}」。原始清单保持原样。</p>{coverage}</section>
<section><details open><summary>查看决策记录</summary>{trace}</details></section>
<section><h2>如何使用这份报告</h2><p>回看证据组对应的原图和采样协议，再决定是否采用候选清单。缺失字段、重编码后的近重复和相邻区域重叠会限制审计覆盖。若模型已使用这些数据训练，仍需在确定方案后重新训练和评估。</p></section>
</main></html>"""
