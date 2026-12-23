"""Draws the two SVG figures of the start page into docs/figures. Run from the repository root:
python -B -X utf8 v2/scripts/readme_figures.py
The speedups are read from evidence/g10/pairs_table.txt and benchmarks/g10b/G10B_REPORT.md; only cells with 30 test units are drawn."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/figures"
FONT = "font-family=\"'Noto Sans TC','Microsoft JhengHei','PingFang TC',sans-serif\""
INK, SOFT, BLUE, PALE, GREEN, GREY = "#191919", "#666666", "#257de0", "#84b9f3", "#008a17", "#888888"


def text(x, y, s, size=15, fill=INK, anchor="start", weight=400):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>'


def save(name, w, h, body, title):
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" {FONT}>\n<title>{title}</title>\n'
         f'<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
         f'<path d="M0 0L10 5L0 10z" fill="#555"/></marker></defs>\n<rect width="{w}" height="{h}" fill="#ffffff"/>\n' + "\n".join(body) + "\n</svg>\n")
    (OUT / name).write_text(s, encoding="utf-8", newline="\n")
    print(name, len(s))


def cells():
    voice = [("flat" if m[1] == "kws10_primary_flat" else "GAP", int(m[2]), float(m[3])) for m in re.finditer(
        r"^(kws10_\w+)\s+(\d+)\s+B6->B10\s+n=30/30 med=([\d.]+)", (ROOT / "v2/evidence/g10/pairs_table.txt").read_text(encoding="utf-8"), re.M)]
    ecg = [("flat" if m[1] == "flat" else "GAP", int(m[2]), float(m[3])) for m in re.finditer(
        r"^\| ecg5_(flat|gap) \| (\d+)(?: \(primary\))? \| ([\d.]+) \|", (ROOT / "v2/benchmarks/g10b/G10B_REPORT.md").read_text(encoding="utf-8"), re.M)]
    assert len(voice) == 6 and len(ecg) == 8, (voice, ecg)
    return voice, ecg


def speedup():
    voice, ecg = cells()
    b = [text(30, 38, "每個 hop 的週期：整段重算是 2.0 的幾倍", 22, weight=700),
         text(30, 64, "同一顆 SoC、同一個引擎；模擬，30 位說話者或病患的中位數。hop 是每次新進的取樣數。", 14, SOFT)]
    b += [f'<rect x="30" y="82" width="14" height="14" rx="3" fill="{BLUE}"/>', text(50, 94, "事先登錄的主測項", 14, SOFT),
          f'<rect x="190" y="82" width="14" height="14" rx="3" fill="{PALE}"/>', text(210, 94, "其他測項", 14, SOFT)]
    for x0, name, rows in ((30, "語音關鍵字", voice), (520, "心電圖", ecg)):
        b.append(text(x0, 132, name, 17, weight=700))
        for i, (kind, hop, v) in enumerate(rows):
            y, x, w = 148 + 34 * i, x0 + 122, 262 * v / 35
            b += [text(x - 12, y + 16, f"{kind}，hop {hop}", 14, SOFT, "end"),
                  f'<path d="M{x} {y}h{w - 4:.1f}a4 4 0 0 1 4 4v14a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{BLUE if i == 0 else PALE}"/>',
                  text(round(x + w + 8, 1), y + 16, f"{v:.1f} 倍", 14)]
        b.append(f'<path d="M{x0 + 122} 142V{148 + 34 * len(rows)}" stroke="#cccccc"/>')
    save("fig_v2_speedup.svg", 980, 440, b, "Fault-V 2.0：每個 hop 的週期，整段重算是 2.0 的幾倍")


def arch():
    b = [text(20, 34, "Fault-V 2.0 核心（H2T）", 22, weight=700)]
    for x, c, s in ((560, GREEN, "2.0 新增或重做"), (720, BLUE, "沿用 1.0，部分擴充")):
        b += [f'<rect x="{x}" y="20" width="16" height="16" rx="3" fill="#fff" stroke="{c}" stroke-width="2.5"/>', text(x + 24, 33, s, 14, SOFT)]

    def box(x, y, w, h, c, head, *lines):
        n, t = len(lines), y + h / 2 - 11 * len(lines) + 6
        b.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{"#eef7ef" if c == GREEN else "#eff5fd"}" stroke="{c}" stroke-width="2.5"/>')
        b.append(text(x + w / 2, t, head, 17, anchor="middle", weight=700))
        b.extend(text(x + w / 2, t + 22 * (i + 1), s, 14, "#333333", "middle") for i, s in enumerate(lines))

    def line(d, both=True):
        b.append(f'<path d="{d}" fill="none" stroke="#555" stroke-width="2" marker-end="url(#a)"{" marker-start=" + chr(34) + "url(#a)" + chr(34) if both else ""}/>')

    box(20, 60, 200, 110, BLUE, "程式載入", "UART，CRC-32 檢查", "H2C 另有 Wishbone")
    box(300, 60, 380, 110, BLUE, "RV32IM 多週期 CPU", "12 條量化運算自訂指令", "M／U 模式、記憶體保護、中斷（2.0 新增）")
    box(760, 60, 220, 110, BLUE, "周邊", "串流輸入和輸出、計時器", "中斷控制器、UART、GPIO")
    box(20, 250, 200, 110, BLUE, "指令 SRAM", "16 KiB")
    box(300, 250, 150, 110, BLUE, "1.0 的加速器", "DMA、DOT4")
    box(500, 250, 230, 110, GREEN, "串流排程器", "5 個環狀緩衝、8 層設定", "先檢查狀態有效才重用")
    box(780, 250, 200, 110, GREEN, "DOT4 引擎", "內積、偏置、再量化", "ReLU、INT8 打包")
    box(300, 440, 680, 80, BLUE, "資料 SRAM 16 KiB ＋ Scratchpad 4 KiB", "權重、環狀緩衝裡保留的中間結果、輸入和輸出")
    line("M120 170V248", False); line("M220 305H260V115H298", False); line("M680 115H758")
    line("M375 170V248", False); line("M475 172V438"); line("M615 170V248", False)
    line("M732 305H778"); line("M375 362V438"); line("M615 362V438"); line("M880 362V438")
    b += [text(130, 215, "寫入", 14, SOFT), text(252, 215, "取指", 14, SOFT, "end"), text(385, 215, "設定", 14, SOFT), text(625, 215, "新資料到了、開始算", 14, SOFT),
          text(485, 405, "讀寫", 14, SOFT)]
    save("fig_v2_arch.svg", 1000, 540, b, "Fault-V 2.0 核心架構")


if __name__ == "__main__":
    speedup()
    arch()
