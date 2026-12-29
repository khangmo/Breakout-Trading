#!/usr/bin/env python3
"""ve.py - phân tích một mã rồi vẽ hai hình: đa khung (1d, 4h, 1h, 15m) và hình vào lệnh. In luôn báo cáo chữ.

    python ve.py --dir THU_MUC --symbol XAUUSD [--out ket-qua/XAUUSD] [--equity 10000 --risk 50] [--tz 7]

Cần matplotlib. Python đang chạy thiếu thư viện thì chuyển sang Python khai trong biến BK_PYTHON hoặc tệp
python-ve-hinh.txt (một dòng là đường dẫn python) đặt cạnh thư mục scripts.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import bk  # noqa: E402

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    HAVE_MPL = True
except ImportError:
    HAVE_MPL = False

UP, DOWN, C34, C89 = "#26a69a", "#ef5350", "#ff9800", "#2962ff"
INK, MUTED, ZONE, FIB = "#1a1f2b", "#6b7280", "#8a8f99", "#8d6e63"
ENTRY, STOP, TAKE = "#1a237e", "#c62828", "#2e7d32"
WORD = {"TREN": "trên hai EMA", "DUOI": "dưới hai EMA", "GIUA": "giữa hai EMA"}
TITLE = {"breakout": "Breakout rồi test lại", "vung-gia-tri": "Vùng giá trị", "vung-chi-mang": "Vùng chí mạng"}
KIND = {"dow": "Down", "can": "cản", "trendline": "trendline"}


def drawing_python():
    """Python khác có matplotlib, do người dùng khai."""
    path = os.environ.get("BK_PYTHON")
    cfg = os.path.join(os.path.dirname(HERE), "python-ve-hinh.txt")
    if not path and os.path.isfile(cfg):
        with open(cfg, encoding="utf-8") as fh:
            path = fh.readline().strip()
    return path if path and os.path.isfile(path) else None


def relaunch(script: str, argv: list) -> int | None:
    """Chạy lại script bằng Python có matplotlib; None nếu không tìm được."""
    other = drawing_python()
    if other and os.path.abspath(other) != os.path.abspath(sys.executable):
        return subprocess.run([other, "-B", "-I", "-X", "utf8", os.path.abspath(script), *argv]).returncode
    return None


def candles(ax, b, start, e34, e89, lw=1.2):
    n = len(b) - start
    for x in range(n):
        i = start + x
        color = UP if b.c[i] >= b.o[i] else DOWN
        ax.vlines(x, b.l[i], b.h[i], color=color, lw=0.8, zorder=3)
        height = abs(b.c[i] - b.o[i]) or (b.h[i] - b.l[i]) * 0.02
        ax.add_patch(Rectangle((x - 0.35, min(b.o[i], b.c[i])), 0.7, height, color=color, zorder=4))
    ax.plot(range(n), e34[start:], color=C34, lw=lw, zorder=5)
    ax.plot(range(n), e89[start:], color=C89, lw=lw, zorder=5)
    return n


def time_axis(ax, b, start, n, tz, daily):
    step = max(1, n // 6)
    ticks = list(range(0, n, step))
    fmt = "%d/%m/%y" if daily else "%d/%m %Hh"
    ax.set_xticks(ticks)
    ax.set_xticklabels([(b.t[start + x] + timedelta(hours=tz)).strftime(fmt) for x in ticks], fontsize=8, color=MUTED)
    ax.tick_params(axis="y", labelsize=8, colors=MUTED)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def limits(b, start, extra=()):
    lo, hi = min(b.l[start:]), max(b.h[start:])
    span = hi - lo or abs(hi) * 0.01 or 1.0
    for v in extra:
        if v is not None and lo - 0.6 * span <= v <= hi + 0.6 * span:
            lo, hi = min(lo, v), max(hi, v)
    pad = (hi - lo) * 0.06
    return lo - pad, hi + pad


def draw_zones(ax, zones, ylim, alpha=0.22):
    for z in zones:
        if z["hi"] >= ylim[0] and z["lo"] <= ylim[1]:
            ax.axhspan(z["lo"], z["hi"], color=ZONE, alpha=alpha, lw=0, zorder=1)


def overview(res, frames, path, tz):
    """Hình đa khung: mỗi ô một khung, có EMA 34/89, vùng cản và chữ cho biết giá đang ở phía nào."""
    fig, axes = plt.subplots(2, 2, figsize=(16, 10), dpi=110)
    d = bk.decimals_of(res["symbol"], res["price"])
    for ax, name in zip(axes.flat, ("d1", "h4", "h1", "m15")):
        info = res["frames"].get(name)
        if not info:
            ax.axis("off")
            continue
        b = frames[name]
        start = max(0, len(b) - 130)
        n = candles(ax, b, start, bk.ema(b.c, 34), bk.ema(b.c, 89))
        ylim = limits(b, start)
        ax.set_ylim(*ylim)
        ax.set_xlim(-1, n + 2)
        draw_zones(ax, res["zones"], ylim)
        color = TAKE if info["side"] == "TREN" else STOP if info["side"] == "DUOI" else "#b45309"
        ax.set_title(f"{bk.NAMES[name]} · giá {WORD[info['side']]}", fontsize=12, fontweight="bold", color=color, loc="left")
        ax.text(0.995, 0.02, f"EMA34 {info['ema34']:.{d}f} · EMA89 {info['ema89']:.{d}f}", transform=ax.transAxes, ha="right",
                fontsize=8, color=MUTED)
        time_axis(ax, b, start, n, tz, name == "d1")
    gates = " · ".join(f"vào {bk.NAMES[f]}: " + ({"MUA": "chỉ mua", "BAN": "chỉ bán"}.get(g) or "đứng ngoài")
                       for f, g in res["gate"].items())
    fig.suptitle(f"{res['symbol']} · đa khung · giá {res['price']:.{d}f} · {gates}", fontsize=15, fontweight="bold", color=INK)
    fig.text(0.5, 0.008, "Cam: EMA 34 · Xanh: EMA 89 · Ô xám: vùng cản từ 2 lần phản ứng · nến đã đóng · không phải lời khuyên đầu tư",
             ha="center", fontsize=9, color=MUTED)
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def index_of(b, text):
    when = bk.parse_time(text)
    return next((i for i, t in enumerate(b.t) if t >= when), len(b) - 1)


def pick(res):
    """Điểm vào để vẽ: điểm tốt nhất, nếu không có thì một điểm đang chờ hoặc tín hiệu sớm."""
    if res["best"] is not None:
        return res["setups"][res["best"]]
    for states in (bk.ACTIVE, bk.WAITING, ("TIN_HIEU_SOM",)):
        for s in res["setups"]:
            if s["status"] in states:
                return s
    return None


def labels(ax, items, ylim, x):
    """Ghi nhãn mức giá bên phải, đẩy ra để không chồng nhau."""
    gap = (ylim[1] - ylim[0]) * 0.033
    last = None
    for price, text, color in sorted(items):
        y = price if last is None or price - last >= gap else last + gap
        ax.text(x, y, text, color=color, fontsize=9, fontweight="bold", va="center", ha="left", zorder=12,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
        last = y


def setup_chart(res, frames, path, tz):
    """Hình vào lệnh: vùng cản, trendline, Fibonacci, điểm vào, dừng lỗ, chốt lời và đường kịch bản."""
    s = pick(res)
    frame = s["frame"] if s else "h1"
    b = frames[frame]
    d = bk.decimals_of(res["symbol"], res["price"])
    f = lambda x: f"{x:.{d}f}"  # noqa: E731
    e34, e89 = bk.ema(b.c, 34), bk.ema(b.c, 89)
    start = max(0, len(b) - 120)
    if s:
        for key in ("brk_time", "trigger_time"):
            if s.get(key):
                start = min(start, max(0, index_of(b, s[key]) - 30))
    n, future = len(b) - start, 34
    wanted = [s["entry"], s["sl"]] + [t["price"] for t in s["targets"][:2]] if s else []
    ylim = limits(b, start, wanted)

    fig, ax = plt.subplots(figsize=(16, 9), dpi=120)
    candles(ax, b, start, e34, e89, lw=1.6)
    ax.set_ylim(*ylim)
    ax.set_xlim(-1, n + future)
    draw_zones(ax, res["zones"], ylim)
    right = []

    for key, line in (res["lines"].get(frame) or {}).items():
        if not line:
            continue
        ia, ib = index_of(b, line["a"][0]) - start, index_of(b, line["b"][0]) - start
        if ib == ia:
            continue
        slope = (line["b"][1] - line["a"][1]) / (ib - ia)
        end = n + 4 if key == "nguyen" else min(n + 4, index_of(b, line["broken"]) - start + 8)
        ax.plot([ia, end], [line["a"][1], line["a"][1] + slope * (end - ia)], color=INK, lw=1.3, ls=(0, (6, 4)), zorder=6,
                alpha=0.85 if key == "pha" or not s else 0.6)

    structure = res["structure"].get(frame)
    fib = None
    if s and s["type"] == "vung-chi-mang" and s.get("leg"):
        t0, p0, t1, p1 = s["leg"]
        fib = (index_of(b, t0) - start, p0, index_of(b, t1) - start, p1)
    elif structure and not structure["void"]:
        fib = (index_of(b, structure["c1"][0]) - start, structure["c1"][1], index_of(b, structure["c1"][2]) - start, structure["c1"][3])
    if fib:
        x0, p0, x1, p1 = fib
        ax.plot([x0, x1], [p0, p1], color=FIB, lw=1.2, ls=":", marker="o", ms=5, mfc="white", zorder=7)
        for name, r in (("38.2", 0.382), ("50", 0.5), ("61.8", 0.618)):
            level = p1 - r * (p1 - p0)
            if ylim[0] < level < ylim[1]:
                ax.hlines(level, max(x1, 0), n + 2, color=FIB, lw=0.9, ls="-", alpha=0.7, zorder=2)
                ax.text(max(x1, 0), level, f"Fibo {name}", fontsize=8, color=FIB, va="bottom", ha="left", zorder=7)

    card = [f"KẾT LUẬN: {res['verdict']}"]
    if s:
        side = "MUA" if s["side"] == "MUA" else "BÁN"
        kinds = " + ".join(KIND[k] for k in s["kinds"])
        card.append(f"{TITLE[s['type']]}{' (' + kinds + ')' if kinds else ''} · {side} · {bk.NAMES[frame]}")
        card.append(s["status_text"])
        if s.get("zone"):
            lo, hi = s["zone"]
            ax.add_patch(Rectangle((n - 14, lo), 30, hi - lo, fc="#7b1fa2", alpha=0.22, ec="#7b1fa2", lw=1.2, zorder=2))
            ax.text(n + 2, hi, "vùng chí mạng", fontsize=9, color="#7b1fa2", fontweight="bold", va="bottom", zorder=8)
        for key, word in (("brk_time", "phá"), ("trigger_time", "nến vào")):
            if s.get(key):
                i = index_of(b, s[key])
                up = (s["side"] == "MUA") != (key == "trigger_time")
                y = b.h[i] if up else b.l[i]
                off = (ylim[1] - ylim[0]) * (0.075 if up else -0.075)
                ax.annotate(word, xy=(i - start, y), xytext=(i - start - 4, y + off), fontsize=10, fontweight="bold",
                            color=ENTRY, ha="center", arrowprops=dict(arrowstyle="-|>", color=ENTRY, lw=1.6), zorder=11)
        if s["level"] is not None and s["type"] == "breakout" and ylim[0] < s["level"] < ylim[1]:
            ax.hlines(s["level"], max(0, index_of(b, s["brk_time"]) - start - 20), n + 2, color=ENTRY, lw=1.2, ls="--", zorder=6)
        if s["entry"] is not None and s["targets"]:
            entry, sl, tps = s["entry"], s["sl"], s["targets"][:2]
            waiting = s["status"] in bk.WAITING
            x_from = n - 1
            ax.hlines(entry, x_from, n + 20, color=ENTRY, lw=2.0, zorder=9)
            ax.hlines(sl, x_from, n + 20, color=STOP, lw=2.0, zorder=9)
            ax.add_patch(Rectangle((n + 1, min(entry, sl)), 19, abs(entry - sl), fc=STOP, alpha=0.08, ec="none", zorder=1))
            ax.add_patch(Rectangle((n + 1, min(entry, tps[0]["price"])), 19, abs(tps[0]["price"] - entry), fc=TAKE, alpha=0.08,
                                   ec="none", zorder=1))
            right.append((entry, f"{'Chờ vào' if waiting else 'Vào'} {f(entry)}", ENTRY))
            right.append((sl, f"Dừng lỗ {f(sl)}", STOP))
            for k, t in enumerate(tps):
                if ylim[0] < t["price"] < ylim[1]:
                    ax.hlines(t["price"], x_from, n + 20, color=TAKE, lw=1.8, ls="-" if k == 0 else "--", zorder=9)
                    right.append((t["price"], f"Chốt {k + 1} {f(t['price'])} · RR {t['rr']:.1f}", TAKE))
            path_pts = [(n - 1, b.c[-1])] + ([(n + 6, entry)] if waiting else []) + [(n + 17, tps[0]["price"])]
            for (x0, y0), (x1, y1) in zip(path_pts, path_pts[1:]):
                ax.annotate("", xy=(x1, y1), xytext=(x0, y0), zorder=10,
                            arrowprops=dict(arrowstyle="-|>", color=ENTRY, lw=1.6, ls="--"))
            card.append(f"vào {f(entry)} · dừng lỗ {f(sl)} · chốt {f(tps[0]['price'])} (RR {tps[0]['rr']:.1f})")
        if s["confluence"] and s["status"] in bk.ACTIVE + bk.WAITING:
            card.append("trùng: " + ", ".join(s["confluence"]))
        card += s["notes"][:3]
    else:
        gate = " · ".join(f"{bk.NAMES[k]}: {WORD[v['side']]}" for k, v in res["frames"].items())
        card += ["Chưa có điểm vào theo ba cách.", gate]
    ax.hlines(b.c[-1], n - 1, n + 2, color=INK, lw=1, ls=":", zorder=8)
    right.append((b.c[-1], f"đóng {bk.NAMES[frame]} {f(b.c[-1])}", INK))
    labels(ax, right, ylim, n + 20.6)
    early = range(start, start + max(1, n // 3))                 # thẻ kết luận đặt ở góc ít nến hơn
    low_corner = max(b.h[i] for i in early) > ylim[0] + 0.68 * (ylim[1] - ylim[0]) and min(b.l[i] for i in early) > ylim[0] + 0.30 * (ylim[1] - ylim[0])
    ax.text(0.008, 0.015 if low_corner else 0.985, "\n".join(card), transform=ax.transAxes, va="bottom" if low_corner else "top",
            ha="left", fontsize=10, color=INK, zorder=15,
            bbox=dict(boxstyle="round,pad=0.5", fc="#fffdf5", ec="#f9a825", lw=1.4, alpha=0.95))
    ax.set_title(f"{res['symbol']} · {bk.NAMES[frame]} · nến đã đóng đến {bk.local(res['frames'][frame]['asof'], tz)} (UTC{tz:+g})", fontsize=14,
                 fontweight="bold", color=INK, loc="left")
    time_axis(ax, b, start, n, tz, False)
    fig.text(0.5, 0.008, "Ô xám: vùng cản · nét đứt đen: trendline · nâu: Fibonacci · mũi tên là kịch bản có điều kiện, không phải dự báo",
             ha="center", fontsize=9, color=MUTED)
    fig.tight_layout(rect=(0, 0.025, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def stamp(res, tz):
    return (bk.parse_time(res["asof"]) + timedelta(hours=tz)).strftime("%Y%m%d-%H%M")


def render(res, frames, out, tz=7.0, prune=False) -> list:
    """Vẽ hai hình vào thư mục out. prune: chỉ giữ bộ hình mới nhất của mã trong thư mục đó."""
    os.makedirs(out, exist_ok=True)
    base = f"{res['symbol']}_{stamp(res, tz)}"
    paths = [os.path.join(out, base + "_da-khung.png"), os.path.join(out, base + "_vao-lenh.png")]
    overview(res, frames, paths[0], tz)
    setup_chart(res, frames, paths[1], tz)
    if prune:
        keep = {os.path.basename(p) for p in paths}
        for name in os.listdir(out):
            if name.startswith(res["symbol"] + "_") and name.endswith(("_da-khung.png", "_vao-lenh.png")) and name not in keep:
                os.remove(os.path.join(out, name))
    return paths


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(prog="ve.py", description="Phân tích một mã và vẽ hình.")
    ap.add_argument("--dir", required=True)
    ap.add_argument("--symbol", required=True)
    ap.add_argument("--out", help="thư mục lưu hình; mặc định ket-qua/<MÃ>/ và chỉ giữ bộ mới nhất")
    ap.add_argument("--tz", type=float, default=7.0)
    ap.add_argument("--spread-pips", type=float, default=1.5)
    ap.add_argument("--fee", type=float, default=0.001)
    ap.add_argument("--equity", type=float)
    ap.add_argument("--risk", type=float)
    ap.add_argument("--quote-usd", type=float)
    a = ap.parse_args(argv)
    if not HAVE_MPL:
        code = relaunch(__file__, argv)
        if code is not None:
            return code
    try:
        frames = bk.load_dir(a.dir)
        res = bk.analyze(frames, a.symbol, {"spread_pips": a.spread_pips, "fee": a.fee})
    except (OSError, ValueError, KeyError) as exc:
        print(f"Lỗi dữ liệu: {exc}", file=sys.stderr)
        return 2
    print(bk.report(res, a.tz, a.equity, a.risk, a.quote_usd))
    if not HAVE_MPL:
        print("\nKhông vẽ được hình: thiếu matplotlib (python -m pip install matplotlib, hoặc khai BK_PYTHON).", file=sys.stderr)
        return 3
    out = a.out or os.path.join("ket-qua", res["symbol"])
    print()
    for path in render(res, frames, out, a.tz, prune=not a.out):
        print("HÌNH: " + os.path.abspath(path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
