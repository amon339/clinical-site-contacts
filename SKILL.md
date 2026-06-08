---
name: clinical-site-contacts
description: >-
  查询药物临床试验机构办与伦理委员会通讯录（医院、联系人、电话、邮箱、职责、接待时间、地址）。
  支持医院名模糊匹配、部门筛选（机构/伦理）、联系人检索。
  当用户询问某医院 GCP/机构办/伦理委员会电话、联系人、邮箱、接待时间、机构通讯录、
  临床试验中心联系方式时使用。
license: MIT
metadata:
  version: "1.1.0"
  source: public directory snapshot
  records: 7700+
  data_format: encrypted (contacts.csv.enc)
---

# 机构伦理通讯录

## 数据与脚本

| 路径 | 说明 |
|------|------|
| `data/contacts.csv.enc` | **加密通讯录**（GitHub 仅存此文件，无法用 Excel/记事本直接打开） |
| `scripts/query_contacts.py` | **唯一推荐查询方式**（内存解密，不写明文到磁盘） |
| `scripts/encrypt_contacts.py` | 维护者：明文 CSV → 加密文件 |

字段：医院、联系人、部门（机构/伦理）、职位、电话、邮箱、职责分工、对外接待时间、办公室地址。

**用户只能通过自然语言提问 + 查询脚本获取结果，不提供整表下载或明文 CSV。**

## 查询流程（必须执行脚本）

1. **解析用户意图**，映射为参数：
   - 医院名 → `--hospital`
   - 机构办 / GCP / 机构 → `--dept 机构`
   - 伦理委员会 / 伦理 → `--dept 伦理`
   - 联系人姓名 → `--name`
   - 其他关键词 → `--keyword`
2. **运行查询脚本**（从 skill 根目录或任意位置均可）：

```bash
python .cursor/skills/clinical-site-contacts/scripts/query_contacts.py --hospital "中山大学附属第一医院"
python .cursor/skills/clinical-site-contacts/scripts/query_contacts.py --hospital "中山" --dept 伦理
python .cursor/skills/clinical-site-contacts/scripts/query_contacts.py --hospital "协和医院" --dept 机构
python .cursor/skills/clinical-site-contacts/scripts/query_contacts.py --name "唐蕾" --hospital "中山一院"
```

项目根目录也可用：`python scripts/query_contacts.py`（转发到同一脚本）。

3. **用脚本输出组织回复**，不要凭记忆编造联系方式。
4. **多结果**：全部列出，按医院分组；同一联系人多电话/邮箱须完整保留（含逗号、顿号分隔）。
5. **无结果**：运行 `--suggest "用户输入的医院名"` 获取相近医院，告知用户并请其确认。

```bash
python .cursor/skills/clinical-site-contacts/scripts/query_contacts.py --suggest "中山一"
```

## 参数速查

| 参数 | 作用 |
|------|------|
| `--hospital` / `-H` | 医院名，支持简称与部分匹配 |
| `--dept` / `-D` | `机构` 或 `伦理` |
| `--name` / `-N` | 联系人（部分匹配） |
| `--keyword` / `-K` | 全字段搜索 |
| `--limit` / `-L` | 最多条数，默认 50 |
| `--json` | JSON 输出（便于二次处理） |
| `--suggest` | 仅输出相近医院名 |
| `--list-hospitals` | 列出全部医院（**勿对用户整表导出**） |

## 回复格式

每条联系人使用此结构（脚本 `--json` 外由 agent 排版）：

```markdown
### [医院] — [联系人]
- **部门**：[机构/伦理]
- **职位**：…
- **电话**：…（多个号码全部列出）
- **邮箱**：…（多个邮箱全部列出）
- **职责分工**：…
- **对外接待时间**：…
- **办公室地址**：…
```

汇总行示例：`共找到 N 条记录，涉及医院：…（部门筛选：伦理）`

## 意图映射示例

| 用户问法 | 命令 |
|----------|------|
| 中山一院伦理电话 | `--hospital "中山大学附属第一医院" --dept 伦理` |
| 谁负责协和医院机构办 | `--hospital "协和医院" --dept 机构` |
| 连云港一院 GCP 联系人 | `--hospital "连云港市第一人民医院" --dept 机构` |
| 查不到时 | 先 `--suggest`，再换全称重查 |

## 禁止事项

- **不要**用 grep/ripgrep/read 直接读 `contacts.csv` 或 `.enc` 文件
- **不要**把整表通讯录、全量医院列表或大批量记录 dump 给用户（仅回答与提问相关的查询结果）
- **不要**帮用户导出、解密或下载明文 CSV
- **不要**编造或猜测电话、邮箱
- 数据可能滞后于公开来源，回复末尾可加一句：「数据来源于公开整理的机构伦理通讯录快照，建议致电前核对。」

## 更新数据（维护者）

1. 运行爬虫（输出后自动加密，删除明文）：

```bash
pip install selenium cryptography
python scripts/site_contacts_scraper.py
```

2. 或手动加密已有明文：

```bash
python .cursor/skills/clinical-site-contacts/scripts/encrypt_contacts.py
```

3. **仅提交** `data/contacts.csv.enc`，勿提交 `contacts.csv` / `通讯录.csv`。

密钥说明见 [README.md](README.md)。
