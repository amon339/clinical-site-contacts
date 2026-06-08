#!/usr/bin/env python3
"""药物临床试验机构/伦理通讯录查询工具。"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from contact_crypto import decrypt_file_to_text

DEFAULT_ENC = SCRIPT_DIR.parent / "data" / "contacts.csv.enc"

FIELDS = [
    "序号",
    "医院",
    "联系人",
    "部门",
    "职位",
    "电话",
    "邮箱",
    "职责分工",
    "对外接待时间",
    "办公室地址",
]

DEPT_ALIASES = {
    "机构": {"机构", "gcp", "机构办", "机构办公室", "机构办", "irb办"},
    "伦理": {"伦理", "伦理委员会", "伦理办", "irb", "iec"},
}


@dataclass
class Contact:
    序号: str
    医院: str
    联系人: str
    部门: str
    职位: str
    电话: str
    邮箱: str
    职责分工: str
    对外接待时间: str
    办公室地址: str
    score: float = 0.0


def normalize(text: str) -> str:
    if not text:
        return ""
    text = text.strip().lower()
    text = re.sub(r"\s+", "", text)
    text = text.replace("（", "(").replace("）", ")")
    return text


def _read_csv_text(data_path: Path) -> str:
    """从加密文件或本地明文 CSV 读取文本（仅内存，不写磁盘）。"""
    if data_path.suffix == ".enc" or data_path.name.endswith(".csv.enc"):
        return decrypt_file_to_text(data_path)
    if data_path.suffix == ".csv":
        return data_path.read_text(encoding="utf-8-sig")
    raise FileNotFoundError(f"不支持的通讯录格式: {data_path}")


def load_contacts(data_path: Path) -> list[Contact]:
    if not data_path.exists():
        raise FileNotFoundError(f"通讯录数据不存在: {data_path}")

    contacts: list[Contact] = []
    text = _read_csv_text(data_path)
    with io.StringIO(text) as f:
        reader = csv.DictReader(f)
        for row in reader:
            contacts.append(
                Contact(
                    序号=str(row.get("序号", "") or ""),
                    医院=str(row.get("医院", "") or "").strip(),
                    联系人=str(row.get("联系人", "") or "").strip(),
                    部门=str(row.get("部门", "") or "").strip(),
                    职位=str(row.get("职位", "") or "").strip(),
                    电话=str(row.get("电话", "") or "").strip(),
                    邮箱=str(row.get("邮箱", "") or "").strip(),
                    职责分工=str(row.get("职责分工", "") or "").strip(),
                    对外接待时间=str(row.get("对外接待时间", "") or "").strip(),
                    办公室地址=str(row.get("办公室地址", "") or "").strip(),
                )
            )
    return contacts


def resolve_dept(dept: str | None) -> set[str] | None:
    if not dept:
        return None
    key = normalize(dept)
    for canonical, aliases in DEPT_ALIASES.items():
        if key == normalize(canonical) or key in {normalize(a) for a in aliases}:
            return {canonical}
    return {dept.strip()}


def subsequence_score(query: str, text: str) -> float:
    q, t = normalize(query), normalize(text)
    if not q:
        return 0.0
    i = 0
    for ch in t:
        if i < len(q) and q[i] == ch:
            i += 1
    if i == len(q):
        return 55.0 + min(len(q) / max(len(t), 1) * 25, 24.0)
    return 0.0


def hospital_score(query: str, hospital: str) -> float:
    q = normalize(query)
    h = normalize(hospital)
    if not q:
        return 0.0
    if q == h:
        return 100.0
    if h.startswith(q) or q.startswith(h):
        return 90.0
    if q in h:
        return 80.0 + min(len(q) / max(len(h), 1) * 10, 9.0)
    sub = subsequence_score(q, h)
    if sub:
        return sub
    ratio = SequenceMatcher(None, q, h).ratio()
    if ratio >= 0.45:
        return ratio * 70
    return 0.0


def keyword_score(query: str, contact: Contact) -> float:
    q = normalize(query)
    if not q:
        return 0.0
    blob = normalize(
        " ".join(
            [
                contact.医院,
                contact.联系人,
                contact.部门,
                contact.职位,
                contact.电话,
                contact.邮箱,
                contact.职责分工,
                contact.办公室地址,
            ]
        )
    )
    if q in blob:
        return 60.0
    return SequenceMatcher(None, q, blob).ratio() * 50


def filter_contacts(
    contacts: list[Contact],
    *,
    hospital: str | None = None,
    name: str | None = None,
    dept: str | None = None,
    keyword: str | None = None,
    min_score: float = 40.0,
) -> list[Contact]:
    dept_set = resolve_dept(dept)
    results: list[Contact] = []

    for c in contacts:
        if dept_set and c.部门 not in dept_set:
            continue

        if name and normalize(name) not in normalize(c.联系人):
            continue

        score = 0.0
        if hospital:
            score = hospital_score(hospital, c.医院)
            if score < min_score:
                continue
        elif keyword:
            score = keyword_score(keyword, c)
            if score < min_score * 0.75:
                continue
        else:
            score = 1.0

        c.score = score
        results.append(c)

    results.sort(key=lambda x: (-x.score, x.医院, x.部门, x.联系人))
    return results


def unique_hospitals(contacts: list[Contact]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for c in contacts:
        if c.医院 and c.医院 not in seen:
            seen.add(c.医院)
            ordered.append(c.医院)
    return ordered


def suggest_hospitals(contacts: list[Contact], query: str, limit: int = 8) -> list[str]:
    if not normalize(query):
        return []

    scored: list[tuple[float, str]] = []
    for name in unique_hospitals(contacts):
        s = hospital_score(query, name)
        if s >= 30.0:
            scored.append((s, name))

    scored.sort(key=lambda x: (-x[0], x[1]))
    return [name for _, name in scored[:limit]]


def format_contact(c: Contact, index: int | None = None) -> str:
    prefix = f"### {index}. " if index is not None else "### "
    lines = [
        f"{prefix}{c.医院} — {c.联系人}",
        f"- **部门**：{c.部门 or '（未填写）'}",
        f"- **职位**：{c.职位 or '（未填写）'}",
        f"- **电话**：{c.电话 or '（未填写）'}",
        f"- **邮箱**：{c.邮箱 or '（未填写）'}",
        f"- **职责分工**：{c.职责分工 or '（未填写）'}",
        f"- **对外接待时间**：{c.对外接待时间 or '（未填写）'}",
        f"- **办公室地址**：{c.办公室地址 or '（未填写）'}",
    ]
    return "\n".join(lines)


def format_results(
    results: list[Contact],
    *,
    hospital: str | None,
    dept: str | None,
    suggestions: list[str],
) -> str:
    if not results:
        parts = ["未找到匹配的通讯录记录。"]
        if hospital:
            parts.append(f"查询医院：{hospital}")
        if dept:
            parts.append(f"筛选部门：{dept}")
        if suggestions:
            parts.append("\n**相近医院名建议：**")
            for s in suggestions:
                parts.append(f"- {s}")
        else:
            parts.append("\n可尝试缩短医院名、换用简称，或去掉部门筛选后重试。")
        return "\n".join(parts)

    hospitals = sorted({c.医院 for c in results})
    header = [
        f"共找到 **{len(results)}** 条记录",
        f"涉及医院：**{', '.join(hospitals)}**",
    ]
    if dept:
        header.append(f"部门筛选：**{dept}**")

    body = [format_contact(c, i + 1) for i, c in enumerate(results)]
    return "\n\n".join(header + [""] + body)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="机构伦理通讯录查询")
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_ENC,
        help="加密数据路径（默认 contacts.csv.enc）",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        dest="data",
        help="（已弃用，请用 --data）加密或明文 CSV 路径",
    )
    parser.add_argument("--hospital", "-H", help="医院名（支持简称与部分匹配）")
    parser.add_argument("--name", "-N", help="联系人姓名（部分匹配）")
    parser.add_argument("--dept", "-D", help="部门筛选：机构 / 伦理")
    parser.add_argument("--keyword", "-K", help="全字段关键词搜索")
    parser.add_argument("--limit", "-L", type=int, default=50, help="最多返回条数")
    parser.add_argument("--min-score", type=float, default=40.0, help="医院模糊匹配最低分")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--list-hospitals", action="store_true", help="列出全部医院名")
    parser.add_argument("--suggest", help="仅输出与给定医院名相近的建议列表")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        contacts = load_contacts(args.data)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.list_hospitals:
        for name in unique_hospitals(contacts):
            print(name)
        return 0

    if args.suggest:
        for name in suggest_hospitals(contacts, args.suggest):
            print(name)
        return 0

    if not any([args.hospital, args.name, args.dept, args.keyword]):
        print("请至少指定 --hospital、--name、--dept 或 --keyword 之一。", file=sys.stderr)
        return 2

    results = filter_contacts(
        contacts,
        hospital=args.hospital,
        name=args.name,
        dept=args.dept,
        keyword=args.keyword,
        min_score=args.min_score,
    )[: args.limit]

    suggestions: list[str] = []
    if not results and args.hospital:
        suggestions = suggest_hospitals(contacts, args.hospital)

    if args.json:
        payload = {
            "count": len(results),
            "results": [{k: v for k, v in asdict(c).items() if k != "score"} for c in results],
            "suggestions": suggestions,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(
        format_results(
            results,
            hospital=args.hospital,
            dept=args.dept,
            suggestions=suggestions,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
