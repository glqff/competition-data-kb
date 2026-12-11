#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""competition-data-kb CI 校验。

校验对象：02-metrics/*.md 里的 yaml 代码块（GET 指标必填项）。
缺字段即失败，防止知识库退化成没人维护的文档。
"""
import sys
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
METRIC_DIR = ROOT / "02-metrics"

# GET「编辑指标」弹窗的必填项
REQUIRED_METRIC = ["指标名称", "指标类型", "编码", "业务口径", "SQL", "时间字段", "负责人"]
# 非必填但强烈建议
RECOMMENDED = ["同义词", "数据源"]

VALID_TYPE = {"原子", "派生", "复合"}
PLACEHOLDER = "待填"


def extract_yaml_blocks(text):
    """抠出 ```yaml ... ``` 代码块。"""
    blocks, cur, inside = [], [], False
    for line in text.splitlines():
        if line.strip().startswith("```yaml"):
            inside, cur = True, []
            continue
        if inside and line.strip().startswith("```"):
            blocks.append("\n".join(cur))
            inside = False
            continue
        if inside:
            cur.append(line)
    return blocks


def parse_top_fields(block):
    """只取顶层 key（不缩进的），值为空时看后续缩进行是否为嵌套块。"""
    lines = block.splitlines()
    fields = {}
    for i, line in enumerate(lines):
        if not line or line.lstrip().startswith("#"):
            continue
        if line[0] in (" ", "\t"):
            continue
        m = re.match(r"^([^\s:]+)\s*:\s*(.*)$", line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in ("|", ">", "|-", ">-"):
            fields[key] = "<block>"
            continue
        if val:
            fields[key] = val
            continue
        nested = False
        for nxt in lines[i + 1:]:
            if not nxt.strip():
                continue
            if nxt[0] in (" ", "\t"):
                nested = True
            break
        fields[key] = "<nested>" if nested else ""
    return fields


def main():
    errors, warns, checked = [], [], 0

    if not METRIC_DIR.exists():
        print(f"[error] 找不到目录 {METRIC_DIR}")
        return 1

    files = sorted(METRIC_DIR.glob("*.md"))
    if not files:
        print("[error] 02-metrics 下没有 md 文件")
        return 1

    codes = {}
    for f in files:
        blocks = extract_yaml_blocks(f.read_text(encoding="utf-8"))
        if not blocks:
            continue
        for idx, block in enumerate(blocks, 1):
            fields = parse_top_fields(block)
            if "编码" not in fields and "指标名称" not in fields:
                continue  # 不是指标块，跳过
            checked += 1
            name = fields.get("指标名称", f"块{idx}")

            for k in REQUIRED_METRIC:
                v = fields.get(k, "")
                if not v:
                    errors.append(f"{f.name} / {name}: 缺必填 `{k}`")
                elif v.startswith(PLACEHOLDER):
                    warns.append(f"{f.name} / {name}: `{k}` 仍是占位 {PLACEHOLDER}")

            for k in RECOMMENDED:
                if not fields.get(k):
                    warns.append(f"{f.name} / {name}: 建议补 `{k}`")

            t = fields.get("指标类型", "")
            if t and t not in VALID_TYPE:
                errors.append(f"{f.name} / {name}: 指标类型 `{t}` 非法，应为 原子/派生/复合")

            code = fields.get("编码", "")
            if code:
                if code in codes:
                    errors.append(f"{f.name} / {name}: 编码 `{code}` 重复（已出现在 {codes[code]}）")
                else:
                    codes[code] = f.name

            # 只有明细表(ods_)需要自己排测试数据；汇总表(ads_)在上游已排
            if "is_test" not in block and "ods_" in block:
                warns.append(f"{f.name} / {name}: SQL 查了 ods_ 明细表但未见 is_test 过滤，请确认")

    print(f"扫描 {checked} 个指标定义")
    for w in warns:
        print(f"[warn]  {w}")
    for e in errors:
        print(f"[error] {e}")

    if errors:
        print(f"\n校验失败：{len(errors)} 个错误，{len(warns)} 个提醒")
        return 1

    print(f"\n校验通过：{len(warns)} 个提醒")
    return 0


if __name__ == "__main__":
    sys.exit(main())