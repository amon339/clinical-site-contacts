#!/usr/bin/env python3
"""维护者工具：明文 CSV → data/contacts.csv.enc（可选删除明文）。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from contact_crypto import encrypt_file

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_PLAIN = SCRIPT_DIR.parent / "data" / "contacts.csv"
DEFAULT_ENC = SCRIPT_DIR.parent / "data" / "contacts.csv.enc"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="加密机构伦理通讯录 CSV")
    parser.add_argument(
        "--input",
        "-i",
        type=Path,
        default=DEFAULT_PLAIN,
        help=f"明文 CSV 路径（默认 {DEFAULT_PLAIN.name}）",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=DEFAULT_ENC,
        help=f"加密输出路径（默认 {DEFAULT_ENC.name}）",
    )
    parser.add_argument(
        "--keep-plain",
        action="store_true",
        help="保留明文 CSV（仅本地调试，勿提交 Git）",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.input.exists():
        print(f"找不到明文 CSV: {args.input}", file=sys.stderr)
        return 1

    encrypt_file(args.input, args.output)
    print(f"已加密 {args.input} → {args.output}（{args.output.stat().st_size} 字节）")

    if not args.keep_plain:
        args.input.unlink()
        print(f"已删除明文: {args.input}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
