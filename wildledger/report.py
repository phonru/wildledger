"""Small text summary and a single-file offline report with embedded structural data."""
from base64 import b64encode
from hashlib import sha256
from importlib.resources import files
import json

STATES = {"different": "有差异", "review": "待核实", "unpaired": "未配对", "equal": "所比项相同"}
BASIS = {
    "id": "同题型、唯一题号、同题名且题面文字相同",
    "name": "题号有空缺，按同题型、唯一同名与相同题面文字配对",
    "unmatched": "原题库中未找到同类候选",
    "reused_id": "同类题号重复，无法确定对应关系",
    "reused_name": "同类题名重复，无法按名称确认",
    "conflicting_id": "题名相同，非空题号不同",
    "claimed_id": "按同名找到的题库题号已出现在测验另一题",
    "text_mismatch": "题名或题面文字不一致，请先核对题目版本",
    "source_identity": "题库的题号、题名或题面结构存疑",
    "target_identity": "测验的题号、题名或题面结构存疑",
}
PROBLEMS = {
    "repeated": "同一位置有多个字段或容器",
    "absent": "缺少字段",
    "blank": "字段内容为空",
    "unexpected": "结构超出支持范围",
    "index": "编号或计数不符合要求",
    "duplicate_name": "通配符名称重复",
    "duplicate_number": "保存行编号重复",
}
HEADS = {"source": "题库", "target": "测验"}
CAVEAT = "只核对已导出数据。测验可能固定旧版，请核实题目版本。不能据此推断丢失或重导结果。"


def summary(report: dict) -> str:
    heading = "核数页" + (" · 虚构示例" if report["demo"] else "")
    a, b = report["source"]["calculated"], report["target"]["calculated"]
    lines = [f"{heading}　题库 {a} 道计算题 → 测验 {b} 道计算题",
             " / ".join(f"{title} {report['summary'][k]}" for k, title in STATES.items()),
             CAVEAT, "序号按文件中的 question 计，包含分类节点。请用原题库分类导出作参照。"]
    if not b:
        lines.append("测验中没有支持的计算题，无法核对。")
    for row in report["items"]:
        t = row["target"]
        origin = row["source"]
        loc = f"题库 #{origin['ordinal']} 第 {origin['line']} 行" if origin else "无唯一参照"
        lines.append(f"\n测验 #{t['ordinal']} 第 {t['line']} 行 · {loc} · {STATES[row['state']]}")
        lines.append("  " + BASIS[row["basis"]])
        if row["baseline"] is False:
            lines.append("  参照题无保存行，请核对原题库分类导出。")
        for issue in row["problems"]:
            lines.append(f"  {HEADS[issue['side']]} 第 {issue['line']} 行 "
                         f"{issue['field']} · {PROBLEMS[issue['issue']]}")
        for data in row["datasets"]:
            if data["state"] == "equal":
                continue
            where = " / ".join(f"{HEADS[key]} 定义 {data[key]['ordinal']} 第 {data[key]['line']} 行" if data[key]
                               else HEADS[key]+" 未见此定义" for key in HEADS)
            lines.append("  " + where)
            if data["fields"]:
                lines.append("    设置或计数变化 " + ", ".join(data["fields"]))
            if data["rows"]:
                lines.append(f"    差异编号共 {len(data['rows'])} 个，详见 HTML 或 JSON。")
            for side in HEADS:
                info = data[side]
                if info and info["flags"]:
                    lines.append(f"    {HEADS[side]}声明 {info['itemcount']} 行，"
                                 f"实有 {info['actual']} 行，请检查编号和计数。")
    return "\n".join(lines) + "\n"


def json_text(report):
    return json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n"


def html(report):
    folder = files("wildledger")
    template = (folder / "template.html").read_text(encoding="utf-8")
    css = (folder / "report.css").read_text(encoding="utf-8")
    script = (folder / "viewer.js").read_text(encoding="utf-8")
    data = {"report": report, "states": STATES, "basis": BASIS, "problems": PROBLEMS,
            "caveat": CAVEAT}
    encoded = json_text(data).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    digest = b64encode(sha256(script.encode("utf-8")).digest()).decode("ascii")
    return (template.replace("~DIGEST~", digest).replace("~STYLE~", css)
            .replace("~SCRIPT~", script).replace("~DATA~", encoded))
