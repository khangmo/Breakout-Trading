#!/usr/bin/env python3
"""quet.py - quét nhiều mã theo bộ breakout: tải nến, phân tích, xếp nhóm, vẽ hình cho mã có điểm vào, ghi trang HTML.

    python quet.py                                   # 25 mã: 24 cặp FOREX và XAUUSD (đúng danh sách của bộ chart-* cũ)
    python quet.py --pairs EURUSD,XAUUSD,BTCUSDT
    python quet.py --no-fetch --out-dir ket-qua/quet-20261229-1030   # chạy lại trên nến đã tải
    python quet.py selftest                          # kiểm tra không cần mạng

Kết quả nằm trong ket-qua/quet-<ngày-giờ>/: quet.md, quet.json, index.html (hình nhúng sẵn, bấm để phóng to).
Lượt quét mới dọn nến và hình rời của các lượt cũ cạnh nó, giữ lại bảng và index.html.
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import bk  # noqa: E402
import ve  # noqa: E402

FX = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "EURGBP", "EURJPY", "EURAUD", "EURCAD", "EURCHF",
      "EURNZD", "GBPJPY", "GBPAUD", "GBPCAD", "GBPCHF", "GBPNZD", "AUDJPY", "AUDCAD", "AUDCHF", "AUDNZD", "NZDJPY", "NZDCAD"]
DEFAULT = FX + ["XAUUSD"]      # 25 mã như bộ chart-*; crypto thì gọi tên bằng --pairs
RUN_NAME = re.compile(r"^quet-\d{8}-\d{4}$")
GROUPS = ("CÓ ĐIỂM VÀO", "CHỜ", "CÓ TÍN HIỆU NHƯNG RR THẤP", "CHỜ, RR CHƯA ĐẠT", "THEO DÕI", "ĐỨNG NGOÀI", "LỖI DỮ LIỆU")
WITH_CHART = GROUPS[:4]


def parse_pairs(text: str) -> list:
    out = []
    for item in text.split(","):
        s = bk.clean_symbol(item)
        if s and s not in out:
            out.append(s)
    return out


def fetch(symbol: str, folder: str):
    """Tải bốn khung cho một mã bằng script tương ứng. Trả (được?, lời nhắn)."""
    kind = bk.kind_of(symbol)
    if kind == "fx":
        cmd = ["fetch_fx.py", symbol, "--out-dir", folder, "--frames", "m15,h1,h4,d1"]
    elif kind == "gold":
        cmd = ["fetch_gold.py", "--out-dir", folder, "--frames", "m15,h1,h4,d1"]
    else:
        cmd = ["fetch_klines.py", symbol, "--out-dir", folder]
    try:
        r = subprocess.run([sys.executable, "-B", "-I", "-X", "utf8", os.path.join(HERE, cmd[0]), *cmd[1:]], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=300)
    except subprocess.TimeoutExpired:
        return False, "quá thời gian chờ khi tải"
    text = (r.stdout or "").strip() or (r.stderr or "").strip()
    return r.returncode == 0, text.splitlines()[-1][:200] if text else ""


def analyze_one(symbol: str, folder: str, opts: dict):
    frames = bk.load_dir(folder)
    return bk.analyze(frames, symbol, opts), frames


def row_of(res: dict, tz: float) -> dict:
    """Một dòng bảng: điểm vào tốt nhất, hoặc tín hiệu đang theo dõi."""
    d = bk.decimals_of(res["symbol"], res["price"])
    f = lambda x: "" if x is None else f"{x:.{d}f}"  # noqa: E731
    row = {"symbol": res["symbol"], "group": res["verdict"], "way": "", "frame": "", "side": "", "status": "", "entry": "", "sl": "",
           "tp": "", "rr": "", "note": "", "price": f(res["price"])}
    s = res["setups"][res["best"]] if res["best"] is not None else next(
        (x for x in res["setups"] if x["status"] == "TIN_HIEU_SOM" or x.get("watch_only")), None)
    if s:
        kinds = " + ".join(ve.KIND[k] for k in s["kinds"])
        row.update(way=ve.TITLE[s["type"]] + (f" ({kinds})" if kinds else ""), frame=bk.NAMES[s["frame"]],
                   side="MUA" if s["side"] == "MUA" else "BÁN", status=s["status_text"], entry=f(s["entry"]), sl=f(s["sl"]))
        if s["targets"]:
            row.update(tp=f(s["targets"][0]["price"]), rr=f"{s['targets'][0]['rr']:.1f}")
        row["note"] = "; ".join(s["notes"][:2])
    else:
        row["note"] = " · ".join(f"{bk.NAMES[k]} {ve.WORD[v['side']]}" for k, v in res["frames"].items() if k in ("d1", "h4", "h1"))
    return row


HEAD = ["Mã", "Nhóm", "Cách vào", "Khung", "Chiều", "Trạng thái", "Giá", "Vào", "Dừng lỗ", "Chốt 1", "RR", "Ghi chú"]
KEYS = ["symbol", "group", "way", "frame", "side", "status", "price", "entry", "sl", "tp", "rr", "note"]


def markdown(rows, when: str) -> str:
    out = [f"# Quét breakout {when}", "", " · ".join(f"{g}: {sum(r['group'] == g for r in rows)}" for g in GROUPS
                                                     if any(r["group"] == g for r in rows)), "",
           "| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)]
    out += ["| " + " | ".join(str(r[k]).replace("|", "/") for k in KEYS) + " |" for r in rows]
    out += ["", "Kịch bản có điều kiện theo 8 video. Backtest chưa thấy lợi thế (lỗ sau phí). Không phải lời khuyên đầu tư. Quét nhiều mã dễ gặp tín hiệu ngẫu nhiên."]
    return "\n".join(out) + "\n"


PAGE = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Quét breakout {when}</title>
<style>
body{{margin:0;padding:0 14px 30px;background:#f4f5f7;color:#1a1f2b;font-family:"Segoe UI",Arial,sans-serif}}
h1{{font-size:20px;margin:14px 0 4px}} h2{{font-size:16px;margin:22px 0 8px}} p{{font-size:13px;color:#555;margin:0 0 8px}}
.wrap{{overflow-x:auto;background:#fff;border:1px solid #d8dbe2;border-radius:6px}}
table{{border-collapse:collapse;width:100%;font-size:12.5px}} th,td{{border-bottom:1px solid #e6e8ee;padding:5px 8px;text-align:left;white-space:nowrap}}
th{{background:#eef0f4}} tr.act td:nth-child(2){{color:#2e7d32;font-weight:600}} tr.off td{{color:#8a8f99}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(440px,1fr));gap:10px}}
figure{{margin:0;background:#fff;border:1px solid #d8dbe2;border-radius:6px;overflow:hidden}}
figure img{{display:block;width:100%;cursor:zoom-in}} figcaption{{font-size:12px;padding:5px 8px;color:#444}}
#box{{position:fixed;inset:0;background:rgba(10,12,16,.95);display:none;z-index:9}} #box.on{{display:block}}
#box img{{position:absolute;inset:36px 0 0;margin:auto;max-width:100%;max-height:calc(100% - 36px);cursor:zoom-out}}
#cap{{position:absolute;top:8px;left:12px;color:#fff;font-size:14px}}
</style></head><body>
<h1>Quét breakout {when}</h1>
<p>{summary}</p><p>Kịch bản có điều kiện theo 8 video. Backtest chưa thấy lợi thế (lỗ sau phí). Không phải lời khuyên đầu tư. Bấm hình để phóng to, ← → đổi hình, Esc đóng.</p>
<div class="wrap">{table}</div>
<h2>Hình ({count})</h2><div class="grid">{figures}</div>
<div id="box" role="dialog" aria-modal="true"><span id="cap"></span><img alt=""></div>
<script>
const ims=[...document.querySelectorAll("figure img")],box=document.getElementById("box"),big=box.querySelector("img"),cap=document.getElementById("cap");
let at=0;
function show(i){{at=(i+ims.length)%ims.length;big.src=ims[at].src;cap.textContent=ims[at].alt;box.classList.add("on");document.body.style.overflow="hidden";}}
function hide(){{box.classList.remove("on");document.body.style.overflow="";}}
ims.forEach((im,i)=>im.addEventListener("click",()=>show(i)));
box.addEventListener("click",hide);
document.addEventListener("keydown",e=>{{if(!box.classList.contains("on"))return;
if(e.key==="Escape")hide();else if(e.key==="ArrowLeft")show(at-1);else if(e.key==="ArrowRight")show(at+1);}});
</script>
</body></html>
"""


def page(rows, pictures, when: str) -> str:
    esc = html.escape
    th = "".join(f"<th>{esc(x)}</th>" for x in HEAD)
    trs = []
    for r in rows:
        cls = "act" if r["group"] in GROUPS[:2] else "off" if r["group"] in GROUPS[5:] else ""
        trs.append(f'<tr class="{cls}">' + "".join(f"<td>{esc(str(r[k]))}</td>" for k in KEYS) + "</tr>")
    figures = []
    for symbol, label, path in pictures:
        with open(path, "rb") as fh:
            data = base64.b64encode(fh.read()).decode("ascii")
        figures.append(f'<figure><img alt="{esc(symbol)} · {esc(label)}" src="data:image/png;base64,{data}">'
                       f"<figcaption>{esc(symbol)} · {esc(label)}</figcaption></figure>")
    summary = " · ".join(f"{g}: {sum(r['group'] == g for r in rows)}" for g in GROUPS if any(r["group"] == g for r in rows))
    return PAGE.format(when=esc(when), summary=esc(summary), table=f"<table><tr>{th}</tr>{''.join(trs)}</table>",
                       count=len(figures), figures="".join(figures))


def tidy(out_dir: str) -> int:
    """Xóa nến và hình rời của các lượt cũ hơn cạnh out_dir (hình đã nằm trong index.html). Chỉ đụng thư mục quet-ngày-giờ đã chạy xong."""
    root, name = os.path.split(os.path.abspath(out_dir))
    if not RUN_NAME.match(name):
        return 0
    removed = 0
    for other in os.listdir(root):
        run = os.path.join(root, other)
        if other < name and RUN_NAME.match(other) and os.path.isfile(os.path.join(run, "index.html")):
            for sub in ("du-lieu", "hinh"):
                if os.path.isdir(os.path.join(run, sub)):
                    shutil.rmtree(os.path.join(run, sub), ignore_errors=True)
                    removed += 1
    return removed


def scan(pairs, out_dir, opts, tz=7.0, no_fetch=False, charts=True, workers=3, log=print) -> list:
    data = os.path.join(out_dir, "du-lieu")
    os.makedirs(data, exist_ok=True)
    errors = {}
    if not no_fetch:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            for symbol, (ok, message) in zip(pairs, pool.map(lambda s: fetch(s, os.path.join(data, s)), pairs)):
                if not ok:
                    errors[symbol] = message
    results, rows = [], []
    for symbol in pairs:
        if symbol in errors:
            rows.append(dict.fromkeys(KEYS, "") | {"symbol": symbol, "group": "LỖI DỮ LIỆU", "note": errors[symbol]})
            continue
        try:
            res, frames = analyze_one(symbol, os.path.join(data, symbol), opts)
        except (OSError, ValueError, KeyError, ZeroDivisionError) as exc:
            rows.append(dict.fromkeys(KEYS, "") | {"symbol": symbol, "group": "LỖI DỮ LIỆU", "note": str(exc)[:200]})
            continue
        results.append((res, frames))
        rows.append(row_of(res, tz))
    order = {g: i for i, g in enumerate(GROUPS)}
    rows.sort(key=lambda r: (order[r["group"]], -float(r["rr"] or 0), r["symbol"]))
    pictures = []
    if charts:
        by_symbol = {res["symbol"]: (res, frames) for res, frames in results}
        for r in rows:
            if r["group"] in WITH_CHART:
                res, frames = by_symbol[r["symbol"]]
                over, setup = ve.render(res, frames, os.path.join(out_dir, "hinh"), tz)
                pictures += [(r["symbol"], f"{r['group']}: {r['way']} {r['side']}", setup), (r["symbol"], "đa khung", over)]
    closed = [bk.parse_time(res["asof"]) for res, _ in results]
    when = (max(closed) + timedelta(hours=tz)).strftime("%d/%m %H:%M") + f" (UTC{tz:+g})" if closed else ""
    old = [r for r in rows if r["group"] != "LỖI DỮ LIỆU"]
    if closed and datetime.now(timezone.utc) - max(closed) > timedelta(hours=3) and old:
        log("CHÚ Ý: nến mới nhất đã đóng hơn 3 giờ trước (thường là cuối tuần): kết quả chỉ là tình trạng lúc đóng cửa.")
    with open(os.path.join(out_dir, "quet.md"), "w", encoding="utf-8") as fh:
        fh.write(markdown(rows, when))
    with open(os.path.join(out_dir, "quet.json"), "w", encoding="utf-8") as fh:
        json.dump({"when": when, "rows": rows, "results": [res for res, _ in results]}, fh, ensure_ascii=False, indent=1)
    if charts:
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as fh:
            fh.write(page(rows, pictures, when))
    log(markdown(rows, when))
    return rows


def selftest() -> int:
    import tempfile
    fails = 0

    def check(name, ok, detail=""):
        nonlocal fails
        print(("OK   " if ok else "FAIL ") + name + (f" | {detail}" if detail and not ok else ""))
        fails += 0 if ok else 1

    check("danh sách mặc định: 25 mã (24 cặp FOREX và XAUUSD), không trùng", len(DEFAULT) == 25 == len(set(DEFAULT)) and DEFAULT[-1] == "XAUUSD")
    check("--pairs: nhận cả dạng EUR/USD, bỏ trùng", parse_pairs("eur/usd, EURUSD,xauusd") == ["EURUSD", "XAUUSD"])
    path = [(1, 100)] + [(40, 100 + 6 * i + (4 if i % 2 else 0)) for i in range(1, 14)]
    with tempfile.TemporaryDirectory() as td:
        run = os.path.join(td, "quet-20261229-1000")
        folder = os.path.join(run, "du-lieu", "BTCUSDT")
        os.makedirs(folder)
        for name, secs in bk.SECONDS.items():
            b = bk._series(path, step=secs)
            with open(os.path.join(folder, name + ".csv"), "w", encoding="utf-8") as fh:
                fh.write("time,open,high,low,close,volume,closed\n" + "".join(
                    f"{int(b.t[i].timestamp() * 1000)},{b.o[i]},{b.h[i]},{b.l[i]},{b.c[i]},0,1\n" for i in range(len(b))))
        rows = scan(["BTCUSDT", "EURUSD"], run, {}, no_fetch=True, charts=ve.HAVE_MPL, log=lambda *_: None)
        check("quét trên nến đã lưu: mã có dữ liệu được phân tích, mã thiếu nến vào nhóm LỖI DỮ LIỆU",
              {r["symbol"]: r["group"] == "LỖI DỮ LIỆU" for r in rows} == {"BTCUSDT": False, "EURUSD": True}, str(rows))
        check("ghi quet.md, quet.json" + (" và index.html" if ve.HAVE_MPL else ""),
              all(os.path.isfile(os.path.join(run, n)) for n in ["quet.md", "quet.json"] + (["index.html"] if ve.HAVE_MPL else [])))
        newer = os.path.join(td, "quet-20261229-1100")
        os.makedirs(newer)
        if not ve.HAVE_MPL:
            open(os.path.join(run, "index.html"), "w").close()
        check("dọn lượt cũ: xóa nến, giữ bảng và trang", tidy(newer) >= 1 and not os.path.isdir(os.path.join(run, "du-lieu"))
              and os.path.isfile(os.path.join(run, "quet.md")) and os.path.isfile(os.path.join(run, "index.html")))
    print("\nResult:", "ALL PASSED" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(prog="quet.py", description="Quét nhiều mã theo bộ breakout.")
    ap.add_argument("--pairs", help="ví dụ EURUSD,XAUUSD,BTCUSDT (mặc định 25 mã: 24 cặp FOREX và XAUUSD)")
    ap.add_argument("--out-dir", help="mặc định ket-qua/quet-<ngày-giờ>")
    ap.add_argument("--no-fetch", action="store_true", help="dùng nến đã tải trong OUT_DIR/du-lieu")
    ap.add_argument("--no-charts", action="store_true", help="chỉ bảng, không cần matplotlib")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--tz", type=float, default=7.0)
    ap.add_argument("--spread-pips", type=float, default=1.5)
    ap.add_argument("--fee", type=float, default=0.001)
    a = ap.parse_args(argv)
    if not a.no_charts and not ve.HAVE_MPL:
        code = ve.relaunch(__file__, argv)
        if code is not None:
            return code
        print("Không có matplotlib: chỉ ghi bảng (cài matplotlib hoặc khai BK_PYTHON để có hình).", file=sys.stderr)
    pairs = parse_pairs(a.pairs) if a.pairs else list(DEFAULT)
    out_dir = a.out_dir or os.path.join("ket-qua", "quet-" + (datetime.now(timezone.utc) + timedelta(hours=a.tz)).strftime("%Y%m%d-%H%M"))
    scan(pairs, out_dir, {"spread_pips": a.spread_pips, "fee": a.fee}, a.tz, a.no_fetch, not a.no_charts and ve.HAVE_MPL, a.workers)
    removed = tidy(out_dir)
    if removed:
        print(f"Đã dọn nến và hình rời của lượt quét cũ ({removed} thư mục).")
    page_path = os.path.abspath(os.path.join(out_dir, "index.html"))
    print("TRANG: " + page_path if os.path.isfile(page_path) else "BẢNG: " + os.path.abspath(os.path.join(out_dir, "quet.md")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
