#!/usr/bin/env python3
from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
from pathlib import Path

DATE_RE = re.compile(r"^(\d{8})_")
NEWEST_DIR_RE = re.compile(r"^newest_(\d{8})_(\d{8})$")


def parse_yyyymmdd(value: str) -> dt.date:
    try:
        return dt.datetime.strptime(value, "%Y%m%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid date '{value}', expected YYYYMMDD") from exc


def iter_md_files(base_dirs: list[Path]) -> list[Path]:
    files: list[Path] = []
    for base in base_dirs:
        if not base.exists():
            continue
        files.extend(base.rglob("*.md"))
    return files


def extract_file_date(path: Path) -> dt.date | None:
    m = DATE_RE.match(path.name)
    if not m:
        return None
    try:
        return dt.datetime.strptime(m.group(1), "%Y%m%d").date()
    except ValueError:
        return None


def flatten_name(data_root: Path, file_path: Path) -> str:
    rel = file_path.relative_to(data_root)
    parts = list(rel.parts)
    return "_".join(parts)


def unique_target(path: Path) -> Path:
    if not path.exists():
        return path

    stem = path.stem
    suffix = path.suffix
    idx = 1
    while True:
        candidate = path.with_name(f"{stem}__dup{idx}{suffix}")
        if not candidate.exists():
            return candidate
        idx += 1


def find_latest_newest_dir(data_root: Path) -> tuple[Path, dt.date, dt.date]:
    """Return (dir_path, start_date, end_date) for the newest matching newest_* folder.

    "Newest" means max (end_date, start_date) parsed from the directory name.
    """
    candidates: list[tuple[Path, dt.date, dt.date]] = []
    if not data_root.is_dir():
        raise FileNotFoundError(f"data root not found: {data_root}")
    for child in data_root.iterdir():
        if not child.is_dir():
            continue
        m = NEWEST_DIR_RE.match(child.name)
        if not m:
            continue
        start_s, end_s = m.group(1), m.group(2)
        start_d = parse_yyyymmdd(start_s)
        end_d = parse_yyyymmdd(end_s)
        candidates.append((child, start_d, end_d))
    if not candidates:
        raise FileNotFoundError(
            f"no newest_{{YYYYMMDD}}_{{YYYYMMDD}} directory under {data_root}"
        )
    best = max(candidates, key=lambda t: (t[2], t[1]))
    return best[0], best[1], best[2]


def existing_flat_basenames(recent_dir: Path) -> set[str]:
    if not recent_dir.is_dir():
        return set()
    return {p.name for p in recent_dir.glob("*.md")}


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Copy md files from data/column and data/user whose filename date "
            "(YYYYMMDD prefix) is >= fromdate, into flattened newest_{from}_{end} directory."
        )
    )
    parser.add_argument(
        "fromdate",
        nargs="?",
        default=None,
        type=parse_yyyymmdd,
        help=(
            "start date (YYYYMMDD), inclusive. "
            "If omitted, uses end_date from the latest data/newest_* directory."
        ),
    )
    parser.add_argument(
        "--data-root",
        default="data",
        type=Path,
        help="data root path (default: data)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show selected files without copying",
    )
    args = parser.parse_args()

    data_root = args.data_root.resolve()
    existing_names: set[str] | None = None

    if args.fromdate is None:
        recent_newest_dir, _start_d, end_d = find_latest_newest_dir(data_root)
        args.fromdate = end_d
        existing_names = existing_flat_basenames(recent_newest_dir)
        print(
            f"fromdate inferred from {recent_newest_dir.name} "
            f"(end_date={end_d.strftime('%Y%m%d')}, "
            f"skip {len(existing_names)} existing flat names)"
        )

    sources = [data_root / "column", data_root / "user"]

    all_md = iter_md_files(sources)
    selected: list[tuple[Path, dt.date]] = []

    for md in all_md:
        file_date = extract_file_date(md)
        if file_date is None:
            continue
        if file_date >= args.fromdate:
            if existing_names is not None:
                flat = flatten_name(data_root, md)
                if flat in existing_names:
                    continue
            selected.append((md, file_date))

    if not selected:
        print(f"No matching files found for >= {args.fromdate.strftime('%Y%m%d')}")
        return 0

    enddate = max(d for _, d in selected)
    out_dir = data_root / f"newest_{args.fromdate.strftime('%Y%m%d')}_{enddate.strftime('%Y%m%d')}"
    out_dir.mkdir(parents=True, exist_ok=True)

    copied = 0
    for src, _ in sorted(selected, key=lambda x: str(x[0])):
        new_name = flatten_name(data_root, src)
        target = unique_target(out_dir / new_name)
        if args.dry_run:
            print(f"[dry-run] {src} -> {target}")
            copied += 1
            continue

        shutil.copy2(src, target)
        copied += 1

    print(f"Matched: {len(selected)}")
    print(f"Output: {out_dir}")
    print(f"Copied: {copied}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
