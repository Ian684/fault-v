"""E50 review packet generator: a seeded, gate-stratified sample of the PASS rows of ACCEPTANCE.csv plus all main claims.

  python v2/docs/reviews/E50/make_packet.py      (writes PACKET.md and FINDINGS.csv next to this file)

The seed and the sampling rule are fixed here so anyone can redraw the same sample and see it was not chosen.
"""
import csv, os, random, re

SEED = 20261212
HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
rows = list(csv.DictReader(open(os.path.join(V2, "docs", "acceptance", "ACCEPTANCE.csv"), encoding="utf-8")))
index = open(os.path.join(V2, "evidence", "INDEX.md"), encoding="utf-8").read()

# rule: one PASS row per gate (every gate covered), then fill to ceil(20 % of all rows) from the rest, all seeded
rng = random.Random(SEED)
passed = [r for r in rows if r["status"] == "PASS"]
gates = sorted({r["gate"] for r in passed}, key=lambda g: int(g[1:]))
pick = [rng.choice([r for r in passed if r["gate"] == g]) for g in gates]
need = -(-len(rows) * 20 // 100)
rest = [r for r in passed if r not in pick]
pick += rng.sample(rest, max(0, need - len(pick)))
pick.sort(key=lambda r: int(r["ID"][1:]))


def evidence_line(eid):
    for e in re.split(r"[;, ]+", eid):
        if not e:
            continue
        m = re.search(r"^\|\s*" + re.escape(e) + r"\s*\|.*$", index, re.M) or re.search(r"^##\s*" + re.escape(e) + r".*$", index, re.M)
        if m:
            return m.group(0)[:400]
    return "(not found in evidence/INDEX.md: record this as a finding)"


claims = [l for l in open(os.path.join(V2, "docs", "CLAIM_EVIDENCE_MAP.md"), encoding="utf-8") if re.match(r"^\| C\d+ \|", l)]

L = []
L += ["# E50 審查包（acceptance 抽查 + 主要宣稱）", "",
      f"- 產生方式：`python v2/docs/reviews/E50/make_packet.py`；亂數種子 {SEED}。",
      f"- 抽樣規則：每個 gate 先抽 1 列 PASS，再從其餘 PASS 列補到總列數的 20%（{len(rows)} 列 → {need} 列）。",
      "  任何人用同一個種子重跑都會得到同一份樣本，證明不是挑過的。",
      "- 審查者紀錄：專案負責人審查，實作為 Claude（AI）與 Codex（AI 工具）。報告會照實寫出這項獨立性的限制。",
      "- 結果填在同資料夾的 `FINDINGS.csv`，每列一個判定：AGREE、DISAGREE、CANNOT_CHECK，或 FINDING（請寫明問題）。",
      "", "## 怎麼審（每一項都一樣）", "",
      "1. 讀 requirement 與 pass_condition：這列宣稱了什麼？",
      "2. 打開 evidence 指到的檔案，確認裡面的數字真的滿足 pass_condition，而不是只有一句「PASS」。",
      "3. 有 command 的項目，能重跑就重跑（在 `E:\\Codex\\Fault_V2_Diamond\\fault-v` 下，Python 用 `..\\venv\\Scripts\\python.exe`）。",
      "   需要很久或要 Docker/WSL 的就不用重跑，改成比對 evidence 裡記錄的 hash 與輸出，判定填 CANNOT_CHECK 或只寫比對了什麼。",
      "4. 看 limitation 欄：限制有沒有寫清楚？報告或海報裡的說法有沒有超出它？",
      "5. 任何「我看不懂這個怎麼證明 PASS」本身就是 finding，請直接寫下來。", "",
      "主要宣稱（第 2 部分）同理：數字要對得上 evidence，證據等級（SIM/ROUTED/BOARD_MEASURED…）不能混用，最後一欄的條件要一起說。", "",
      f"## 1. Acceptance 抽樣（{len(pick)} 列）", ""]
for r in pick:
    L += [f"### {r['ID']}（{r['gate']}，目前 {r['status']}）", "",
          f"- **requirement**：{r['requirement']}",
          f"- **pass_condition**：{r['pass_condition']}",
          f"- **evidence_id**：`{r['evidence_id']}`",
          f"- **INDEX 條目**：{evidence_line(r['evidence_id'])}",
          f"- **command**：`{r['command'] or '(none)'}`",
          f"- **limitation**：{r['limitation'] or '(none)'}", ""]
L += ["## 2. 主要宣稱（全部，來自 docs/CLAIM_EVIDENCE_MAP.md）", "",
      "| # | Claim | Number | Class | Evidence | Status | Must be said with it |", "|---|---|---|---|---|---|---|"]
L += [c.rstrip("\n") for c in claims]
L += ["", "C1–C9 是可以說的宣稱，每一條都要對到證據；C10–C17 是必須講的負面結果和不能說的話，請確認報告和育秀盃初稿沒有違反。", ""]
open(os.path.join(HERE, "PACKET.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L))

with open(os.path.join(HERE, "FINDINGS.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["item", "verdict (AGREE/DISAGREE/CANNOT_CHECK/FINDING)", "what I checked", "finding / note", "severity (high/medium/low)"])
    for r in pick:
        w.writerow([r["ID"], "", "", "", ""])
    for c in claims:
        w.writerow([c.split("|")[1].strip(), "", "", "", ""])
print("sample:", " ".join(r["ID"] for r in pick), f"({len(pick)}/{len(rows)}); claims {len(claims)}")
