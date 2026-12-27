#!/usr/bin/env python3
"""临时脚本：将指定目录下知乎 markdown 的标题与正文汇总到一个文本文件。"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

META_RE = re.compile(r"^-\s+(\w+):\s*(.+)$")


def parse_md(text: str) -> tuple[str, dict[str, str], str]:
    lines = text.splitlines()
    title = ""
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()

    meta: dict[str, str] = {}
    body_lines: list[str] = []
    phase = "meta"  # meta -> sep -> body
    for line in lines[1:]:
        if phase == "meta":
            m = META_RE.match(line)
            if m:
                meta[m.group(1)] = m.group(2).strip()
                continue
            if line.strip() == "---":
                phase = "body"
                continue
            if line.strip():
                body_lines.append(line)
            continue
        body_lines.append(line)

    body = "\n".join(body_lines).strip()
    return title, meta, body


def format_entry(index: int, total: int, rel_path: str, kind: str, title: str, meta: dict[str, str], body: str) -> str:
    blocks = [
        "=" * 80,
        f"条目 {index}/{total}",
        f"来源: {rel_path}",
        f"类型: {kind}",
        f"标题: {title or '(无标题)'}",
    ]
    if meta:
        blocks.append("元数据:")
        for key in ("id", "url", "created", "updated"):
            if key in meta:
                blocks.append(f"  {key}: {meta[key]}")
        for key, value in meta.items():
            if key not in ("id", "url", "created", "updated"):
                blocks.append(f"  {key}: {value}")
    blocks.append("正文:")
    blocks.append(body if body else "(空)")
    blocks.append("")
    return "\n".join(blocks)


def collect_md_files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.md"), key=lambda p: (p.parent.name, p.name))


def main() -> None:
    parser = argparse.ArgumentParser(description="汇总目录下 markdown 标题与正文到单个文本文件")
    parser.add_argument(
        "input_dir",
        type=Path,
        nargs="?",
        default=Path("data/user/爆裂拳王_goskboy"),
        help="要汇总的目录（默认: data/user/爆裂拳王_goskboy）",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="输出文件路径（默认: <input_dir>_summary.txt）",
    )
    args = parser.parse_args()

    root = args.input_dir.resolve()
    if not root.is_dir():
        raise SystemExit(f"目录不存在: {root}")

    out = args.output
    if out is None:
        out = root.parent / f"{root.name}_summary.txt"
    out = out.resolve()

    files = collect_md_files(root)
    if not files:
        raise SystemExit(f"未找到 .md 文件: {root}")

    parts: list[str] = [
        f"汇总目录: {root}",
        f"文件数量: {len(files)}",
        "",
    ]
    total = len(files)
    for i, path in enumerate(files, start=1):
        rel = path.relative_to(root).as_posix()
        kind = path.parent.name if path.parent != root else "."
        text = path.read_text(encoding="utf-8")
        title, meta, body = parse_md(text)
        parts.append(format_entry(i, total, rel, kind, title, meta, body))

    out.write_text("\n".join(parts), encoding="utf-8")
    print(f"已汇总 {total} 个文件 -> {out}")


if __name__ == "__main__":
    main()
