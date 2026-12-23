# -*- coding: utf-8 -*-
"""figkit — 石油工程方案配图工厂.

统一风格：白底、宋体、无顶/右边框、300 dpi、宽度 7 in（约 14 cm）。
所有函数签名为 fn(path, ..., title=None)，返回保存路径。
"""
import os
import math
import inspect
from functools import lru_cache
import warnings
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Circle
from matplotlib.lines import Line2D

# Origin 经典配色：黑、红、蓝、绿、品红、橄榄、藏青、橙
PALETTE = ["#000000", "#D62728", "#1F4E9C", "#2E7D32", "#C2185B", "#7A7A00", "#0D47A1", "#E65100"]
LITH = {
    "砂岩": ("#F2D98D", ".."), "泥岩": ("#B7C9A8", "--"), "页岩": ("#8FA88B", "//"),
    "灰岩": ("#BFD4E6", "++"), "白云岩": ("#9FC5E8", "xx"), "膏岩": ("#E8D3F0", "oo"),
    "煤": ("#4A4A4A", "**"), "盐岩": ("#F5F5F5", ".."), "砾岩": ("#D9B38C", "O"),
}

@lru_cache(maxsize=1)
def _fonts():
    custom = os.environ.get("PETRO_CJK_FONT")
    preferred = []
    if custom:
        font_manager.fontManager.addfont(custom)
        preferred.append(font_manager.FontProperties(fname=custom).get_name())
    available = {f.name for f in font_manager.fontManager.ttflist}
    cjk = ["SimSun", "Songti SC", "Noto Serif CJK SC", "Noto Sans CJK SC",
           "Microsoft YaHei", "PingFang SC", "Source Han Serif SC", "WenQuanYi Zen Hei"]
    found = preferred + [name for name in cjk if name in available and name not in preferred]
    if not found:
        # FreeType may expose a multi-language TTC collection by its first
        # face (often JP), even when fontconfig also lists SC.
        found = [name for name in ("Noto Serif CJK JP", "Noto Sans CJK JP") if name in available]
        if found:
            warnings.warn("仅发现 CJK 合集的其它地区字体；请复核汉字字形，正式版建议指定简体中文字体", RuntimeWarning)
    if not found:
        warnings.warn("未找到已知中文字体；请安装 Noto Serif CJK SC 或宋体并检查实际图中文字", RuntimeWarning)
    return found + ["Times New Roman", "DejaVu Serif", "DejaVu Sans"] if "Times New Roman" in available else found + ["DejaVu Serif", "DejaVu Sans"]


def _setup():
    plt.rcParams.update({
        "font.family": _fonts(),
        "font.serif": _fonts(),
        "axes.unicode_minus": False,
        "mathtext.fontset": "stix",
        "font.size": 9,
        "axes.linewidth": 1.0,
        "axes.titlesize": 10,
        "axes.labelsize": 10,
        "legend.fontsize": 8.5,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "xtick.major.size": 4.5,
        "ytick.major.size": 4.5,
        "xtick.minor.size": 2.2,
        "ytick.minor.size": 2.2,
        "xtick.minor.visible": True,
        "ytick.minor.visible": True,
        "legend.frameon": False,
        "lines.linewidth": 1.6,
        "lines.markersize": 5.5,
        "figure.dpi": 150,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.06,
        "axes.prop_cycle": plt.cycler(color=["#000000", "#D62728", "#1F4E9C", "#2E7D32",
                                             "#C2185B", "#7A7A00", "#0D47A1", "#E65100"]),
    })

def _style_axes(fig):
    """Origin 风格：四边框、刻度朝内、主次刻度、无网格。"""
    for ax in fig.axes:
        if hasattr(ax, "get_zlim"):
            continue
        for sp in ax.spines.values():
            sp.set_visible(True)
            sp.set_linewidth(1.0)
            sp.set_color("black")
        ax.tick_params(which="major", direction="in", length=4.5, width=1.0,
                       top=True, right=True)
        ax.tick_params(which="minor", direction="in", length=2.2, width=0.8,
                       top=True, right=True)
        try:
            ax.minorticks_on()
        except Exception:
            pass
        ax.grid(False)


def _save(fig, path, title=None):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    _style_axes(fig)
    if title:
        fig.suptitle(title, fontsize=11.5, y=0.98)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path

def _new(w=7.0, h=4.2):
    _setup()
    fig, ax = plt.subplots(figsize=(w, h))
    return fig, ax

def _fmt(ax, xlabel=None, ylabel=None, grid=True):
    if xlabel: ax.set_xlabel(xlabel)
    if ylabel: ax.set_ylabel(ylabel)
    if grid:
        ax.grid(True, ls=":", lw=0.6, color="#BBBBBB", alpha=0.8)
        ax.set_axisbelow(True)

# ---------------------------------------------------------------- 示意图 / 流程图
def flowchart(path, nodes, edges, title=None, figsize=(7.2, 5.4), box_w=1.7, box_h=0.6):
    """节点：{id,label,row,col,color}；边：[(from,to,label)] 或 [(from,to)]"""
    _setup()
    fig, ax = plt.subplots(figsize=figsize)
    pos = {}
    for n in nodes:
        x, y = n.get("col", 0) * 2.15, -n.get("row", 0) * 1.25
        pos[n["id"]] = (x, y)
        color = n.get("color", "#EAF1F8")
        box = FancyBboxPatch((x - box_w / 2, y - box_h / 2), box_w, box_h,
                             boxstyle="round,pad=0.04,rounding_size=0.06",
                             lw=0.9, edgecolor="#2E5E8C", facecolor=color, zorder=2)
        ax.add_patch(box)
        ax.text(x, y, n["label"], ha="center", va="center", fontsize=9, zorder=3, wrap=True)
    for e in edges:
        a, b = e[0], e[1]
        lbl = e[2] if len(e) > 2 else ""
        x1, y1 = pos[a]; x2, y2 = pos[b]
        if len(e) > 3 and e[3] == "feedback":
            yb = min(y1, y2) - box_h / 2 - 0.45
            pts = [(x1, y1 - box_h / 2), (x1, yb), (x2, yb), (x2, y2 - box_h / 2)]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], lw=0.9,
                    color="#404040", ls="--", zorder=1)
            ax.annotate("", xy=pts[-1], xytext=pts[-2],
                        arrowprops=dict(arrowstyle="-|>", lw=0.9, color="#404040",
                                        linestyle="--"))
            if lbl:
                ax.text((x1 + x2) / 2, yb + 0.06, lbl, ha="center", va="bottom",
                        fontsize=7.5, color="#555555")
            continue
        dx, dy = x2 - x1, y2 - y1
        # 从框边缘出发
        if abs(dx) > abs(dy):
            p1 = (x1 + math.copysign(box_w / 2, dx), y1)
            p2 = (x2 - math.copysign(box_w / 2, dx), y2)
        else:
            p1 = (x1, y1 + math.copysign(box_h / 2, dy))
            p2 = (x2, y2 - math.copysign(box_h / 2, dy))
        arr = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=10,
                              lw=0.9, color="#404040", zorder=1,
                              connectionstyle="arc3,rad=0.0")
        ax.add_patch(arr)
        if lbl:
            ax.text((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + 0.08, lbl,
                    ha="center", va="bottom", fontsize=7.5, color="#555555")
    xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
    ax.set_xlim(min(xs) - 1.2, max(xs) + 1.2)
    ax.set_ylim(min(ys) - 1.9, max(ys) + 0.7)
    ax.axis("off")
    return _save(fig, path, title)

def process_flow(path, steps, title=None, figsize=(7.4, 2.6)):
    """横向工艺流程：steps = [label, ...]，自动编号并加箭头。"""
    _setup()
    fig, ax = plt.subplots(figsize=figsize)
    n = len(steps)
    w = 0.78
    for i, s in enumerate(steps):
        x = i * 1.0
        box = FancyBboxPatch((x - w / 2, -0.32), w, 0.64, boxstyle="round,pad=0.02,rounding_size=0.05",
                             lw=0.9, edgecolor="#2E5E8C", facecolor="#EAF1F8")
        ax.add_patch(box)
        ax.text(x, 0, s.replace("\\n", "\n"), ha="center", va="center", fontsize=8)
        if i < n - 1:
            ax.annotate("", xy=(x + 1 - w / 2, 0), xytext=(x + w / 2, 0),
                        arrowprops=dict(arrowstyle="-|>", lw=0.9, color="#404040"))
    ax.set_xlim(-0.7, (n - 1) + 0.7)
    ax.set_ylim(-0.7, 0.7)
    ax.axis("off")
    return _save(fig, path, title)

# ---------------------------------------------------------------- 地质
def strat_column(path, layers, title=None, figsize=(5.6, 6.4)):
    """layers: [{name, top, bottom, lith, desc}]，单位 m。"""
    _setup()
    fig, ax = plt.subplots(figsize=figsize)
    x0, w = 0.0, 1.0
    for ly in layers:
        top, bot = ly["top"], ly["bottom"]
        color, hatch = LITH.get(ly.get("lith", ""), ("#DDDDDD", ""))
        ax.add_patch(Rectangle((x0, bot), w, top - bot, facecolor=color,
                               edgecolor="#333333", hatch=hatch, lw=0.7))
        ax.text(x0 + w / 2, (top + bot) / 2, ly["name"], ha="center", va="center", fontsize=8.5,
                bbox=dict(facecolor="white", alpha=0.75, edgecolor="none", pad=1.2))
        if ly.get("desc"):
            ax.text(x0 + w + 0.08, (top + bot) / 2, ly["desc"], ha="left", va="center", fontsize=8)
    ax.set_xlim(-0.05, 1.85)
    ax.set_ylim(min(l["top"] for l in layers) - 20, max(l["bottom"] for l in layers) + 20)
    ax.invert_yaxis()
    ax.set_ylabel("深度 / m")
    ax.set_xticks([])
    for sp in ["top", "right", "bottom"]:
        ax.spines[sp].set_visible(False)
    return _save(fig, path, title)

def crossplot(path, x, y, xlabel, ylabel, title=None, logy=False, fit=True, unit=""):
    _setup()
    fig, ax = plt.subplots(figsize=(5.6, 4.2))
    ax.scatter(x, y, s=16, c=PALETTE[0], alpha=0.75, edgecolors="white", linewidths=0.3)
    if fit and len(x) > 2:
        xa = np.asarray(x, float); ya = np.asarray(y, float)
        if logy:
            cf = np.polyfit(xa, np.log10(ya), 1)
            xx = np.linspace(xa.min(), xa.max(), 80)
            yy = 10 ** np.polyval(cf, xx)
            resid = np.log10(ya) - np.polyval(cf, xa)
        else:
            cf = np.polyfit(xa, ya, 1)
            xx = np.linspace(xa.min(), xa.max(), 80)
            yy = np.polyval(cf, xx)
            resid = ya - np.polyval(cf, xa)
        ss_res = float(np.sum(resid ** 2))
        ss_tot = float(np.sum((ya - ya.mean()) ** 2))
        r2 = 1 - ss_res / ss_tot if ss_tot else 1.0
        ax.plot(xx, yy, color=PALETTE[1], lw=1.2,
                label="lg K = %.3fφ %+.3f  $R^2$=%.3f" % (cf[0], cf[1], r2) if logy
                else "y = %.3fx %+.3f  $R^2$=%.3f" % (cf[0], cf[1], r2))
        ax.legend(loc="best", frameon=False)
    if logy: ax.set_yscale("log")
    _fmt(ax, xlabel, ylabel)
    return _save(fig, path, title)

def relative_perm(path, sw, krw, kro, title=None):
    _setup()
    fig, ax = plt.subplots(figsize=(5.6, 4.2))
    ax.plot(sw, krw, color=PALETTE[0], lw=1.6, marker="o", ms=3, label="$K_{rw}$")
    ax.plot(sw, kro, color=PALETTE[1], lw=1.6, marker="s", ms=3, label="$K_{ro}$")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1.02)
    ax.set_xlabel("含水饱和度 $S_w$"); ax.set_ylabel("相对渗透率")
    ax.legend(frameon=False); ax.grid(True, ls=":", lw=0.6)
    return _save(fig, path, title)

# ---------------------------------------------------------------- 钻井
def pressure_window(path, depth, pore, frac, collapse, mud=None, shoes=None, title=None):
    _setup()
    fig, ax = plt.subplots(figsize=(5.6, 6.6))
    ax.plot(pore, depth, color=PALETTE[0], lw=1.5, label="孔隙压力")
    ax.plot(frac, depth, color=PALETTE[1], lw=1.5, label="破裂压力")
    ax.plot(collapse, depth, color=PALETTE[3], lw=1.3, ls="--", label="坍塌压力")
    ax.fill_betweenx(depth, collapse, frac, color="#DDEBF7", alpha=0.65, label="安全密度窗口")
    if mud:
        ax.plot(mud, depth, color="#333333", lw=1.6, label="钻井液密度")
    if shoes:
        for sh in shoes:
            ax.axhline(sh, color="#777777", lw=0.6, ls=":")
    ax.invert_yaxis()
    ax.set_xlabel("压力当量密度 / (g·cm$^{-3}$)")
    ax.set_ylabel("井深 / m")
    ax.legend(frameon=False, loc="upper right")
    ax.grid(True, ls=":", lw=0.6)
    return _save(fig, path, title)

def well_trajectory(path, survey, title=None, target=None, figsize=(7.4, 4.2)):
    """survey: [{md, inc, azi}]，inc/azi 为度。输出垂直投影 + 水平投影。"""
    _setup()
    md, tvd, n, e, hd = _survey_xyz(survey)
    fig, axs = plt.subplots(1, 2, figsize=figsize)
    axs[0].plot(hd, tvd, color=PALETTE[0], lw=1.8)
    axs[0].invert_yaxis()
    axs[0].set_xlabel("水平位移 / m"); axs[0].set_ylabel("垂深 / m"); axs[0].set_title("垂直投影")
    axs[1].plot(e, n, color=PALETTE[2], lw=1.8)
    axs[1].set_xlabel("东向 / m"); axs[1].set_ylabel("北向 / m"); axs[1].set_title("水平投影"); axs[1].axis("equal")
    if target:
        tx, ty = target.get("e", 0), target.get("n", 0)
        axs[1].scatter([tx], [ty], marker="*", s=120, c=PALETTE[1], zorder=3)
        axs[1].annotate("靶点", (tx, ty), xytext=(7, 5), textcoords="offset points", fontsize=8)
    for a in axs:
        a.grid(True, ls=":", lw=0.6)
    fig.tight_layout()
    return _save(fig, path, title)


def _survey_xyz(survey):
    md = np.array([s["md"] for s in survey], float)
    inc = np.radians([s["inc"] for s in survey])
    azi = np.radians([s["azi"] for s in survey])
    tvd = np.zeros_like(md); n = np.zeros_like(md); e = np.zeros_like(md)
    for i in range(1, len(md)):
        dl = md[i] - md[i - 1]
        di, da = inc[i] - inc[i - 1], azi[i] - azi[i - 1]
        dog = math.acos(max(-1, min(1, math.cos(di) - math.sin(inc[i - 1]) * math.sin(inc[i]) * (1 - math.cos(da)))))
        rf = 1.0 if dog < 1e-8 else 2 / dog * math.tan(dog / 2)
        tvd[i] = tvd[i - 1] + dl / 2 * (math.cos(inc[i - 1]) + math.cos(inc[i])) * rf
        n[i] = n[i - 1] + dl / 2 * (math.sin(inc[i - 1]) * math.cos(azi[i - 1]) + math.sin(inc[i]) * math.cos(azi[i])) * rf
        e[i] = e[i - 1] + dl / 2 * (math.sin(inc[i - 1]) * math.sin(azi[i - 1]) + math.sin(inc[i]) * math.sin(azi[i])) * rf
    return md, tvd, n, e, np.hypot(n, e)


def well_trajectory_3d(path, survey, title=None, figsize=(6.2, 5.0)):
    _setup()
    md, tvd, n, e, hd = _survey_xyz(survey)
    fig = plt.figure(figsize=figsize)
    ax = fig.add_subplot(111, projection="3d")
    ax.plot(e, n, tvd, color=PALETTE[1], lw=1.6)
    ax.set_xlabel("E / m"); ax.set_ylabel("N / m"); ax.set_zlabel("垂深 / m")
    ax.set_zlim(float(tvd.max()) * 1.05, 0)
    ax.set_box_aspect((1, 1, 2.6))
    ax.view_init(elev=22, azim=-60)
    return _save(fig, path, title)

def casing_schematic(path, program, title=None, total_depth=None):
    """program: [{name, hole, casing, top, bottom}]，直径单位 mm。"""
    _setup()
    fig, ax = plt.subplots(figsize=(5.6, 6.6))
    depth_max = total_depth or max(p["bottom"] for p in program) * 1.05
    ax.axhline(0, color="#333333", lw=1.2)
    for i, p in enumerate(program):
        cw = 0.18 + 0.5 * p["casing"] / max(q["casing"] for q in program)
        for s in (-1, 1):
            ax.plot([s * cw / 2, s * cw / 2], [p["top"], p["bottom"]], color=PALETTE[0], lw=2.2)
        ax.plot([-cw / 2, cw / 2], [p["bottom"], p["bottom"]], color=PALETTE[0], lw=2.2)
        ax.annotate("%s  φ%s×φ%s" % (p["name"], p["hole"], p["casing"]),
                    xy=(cw / 2, min(p["bottom"], depth_max * 0.98)),
                    xytext=(0.82, p["bottom"]), fontsize=8, va="center",
                    arrowprops=dict(arrowstyle="-", lw=0.6, color="#666666"))
    ax.set_xlim(-1.0, 1.9)
    ax.set_ylim(depth_max, -30)
    ax.set_ylabel("井深 / m")
    ax.set_xticks([])
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.spines["bottom"].set_visible(False)
    return _save(fig, path, title)

def gantt(path, tasks, title=None):
    """tasks: [{name, start, duration}]，单位天。"""
    _setup()
    fig, ax = plt.subplots(figsize=(7.2, max(3.0, 0.42 * len(tasks) + 1)))
    for i, t in enumerate(tasks):
        ax.barh(i, t["duration"], left=t["start"], height=0.55,
                color=PALETTE[i % len(PALETTE)], alpha=0.85, edgecolor="white")
        ax.text(t["start"] + t["duration"] + 1, i, "%d d" % t["duration"], va="center", fontsize=7.5)
    ax.set_yticks(range(len(tasks)))
    ax.set_yticklabels([t["name"] for t in tasks])
    ax.invert_yaxis()
    ax.set_xlabel("日历天")
    ax.grid(True, axis="x", ls=":", lw=0.6)
    return _save(fig, path, title)

# ---------------------------------------------------------------- 生产 / 产能
def sensitivity(path, x, series, xlabel, ylabel, title=None, best_x=None, xunit=""):
    """series: {label: [y...]}"""
    _setup()
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    for i, (k, v) in enumerate(series.items()):
        ax.plot(x, v, marker="o", ms=3.5, lw=1.5, color=PALETTE[i % len(PALETTE)], label=k)
    if best_x is not None:
        ax.axvline(best_x, color="#999999", ls="--", lw=0.9)
        ax.annotate("推荐 %s%s" % (best_x, xunit), xy=(best_x, ax.get_ylim()[0]),
                    xytext=(3, 4), textcoords="offset points", va="bottom", fontsize=8,
                    color="#555555")
    _fmt(ax, xlabel, ylabel)
    ax.legend(frameon=False)
    return _save(fig, path, title)

def bar_compare(path, categories, series, ylabel, title=None, rotate=0):
    _setup()
    fig, ax = plt.subplots(figsize=(7.0, 4.0))
    n = len(series); w = 0.8 / n
    idx = np.arange(len(categories))
    for i, (k, v) in enumerate(series.items()):
        ax.bar(idx + (i - (n - 1) / 2) * w, v, width=w * 0.92,
               color=PALETTE[i % len(PALETTE)], label=k, edgecolor="white")
    ax.set_xticks(idx); ax.set_xticklabels(categories, rotation=rotate)
    _fmt(ax, None, ylabel)
    ax.legend(frameon=False)
    return _save(fig, path, title)

def production_forecast(path, years, gas, water=None, title=None, plateau=None, plateau_end=None):
    _setup()
    fig, ax = plt.subplots(figsize=(7.0, 4.2))
    ax.plot(years, gas, color=PALETTE[2], lw=1.9, label="产气量")
    ax.fill_between(years, gas, color="#BBDEFB", alpha=0.35)
    if plateau or plateau_end:
        lo = plateau[0] if plateau else years[0]
        hi = plateau[1] if plateau else years[0] + plateau_end
        ax.axvspan(lo, hi, color="#FFF2CC", alpha=0.55, zorder=0)
        ax.text((lo + hi) / 2, max(gas) * 0.55, "稳产期", ha="center", fontsize=8,
                color="#555555", bbox=dict(facecolor="white", alpha=0.7, edgecolor="none", pad=1.5))
        ax.set_ylim(0, max(gas) * 1.15)
    _fmt(ax, "生产时间 / a", "产气量 / (10$^4$ m$^3$·d$^{-1}$)")
    if water is not None:
        ax2 = ax.twinx()
        ax2.plot(years, water, color=PALETTE[1], lw=1.4, ls="--", label="产水量")
        ax2.set_ylabel("产水量 / (m$^3$·d$^{-1}$)")
        ax2.spines["right"].set_visible(True)
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = (ax2.get_legend_handles_labels() if water is not None else ([], []))
    ax.legend(h1 + h2, l1 + l2, frameon=False, loc="best")
    return _save(fig, path, title)

def ipr(path, pwf, q, title=None, operating=None, aof=None):
    _setup()
    fig, ax = plt.subplots(figsize=(5.6, 4.2))
    ax.plot(q, pwf, color=PALETTE[0], lw=1.8)
    ax.fill_between(q, pwf, color=PALETTE[0], alpha=0.10)
    if operating:
        ax.scatter([operating[0]], [operating[1]], s=50, c=PALETTE[1], zorder=3, label="设计工作点")
        ax.annotate("Q=%s, p$_{wf}$=%s" % (operating[0], operating[1]),
                    (operating[0], operating[1]), xytext=(10, 10), textcoords="offset points", fontsize=8)
        ax.legend(frameon=False)
    if aof: ax.axvline(aof, color="#999999", ls=":", lw=0.8)
    _fmt(ax, "产气量 / (10$^4$ m$^3$·d$^{-1}$)", "井底流压 / MPa")
    return _save(fig, path, title)

# ---------------------------------------------------------------- 井网 / 管网
def well_pattern(path, wells, boundary=None, title=None, pads=None, figsize=(6.4, 5.6)):
    """wells: [{name,x,y,type}] type∈horizontal/vertical/directional"""
    _setup()
    fig, ax = plt.subplots(figsize=figsize)
    if boundary:
        bx, by = zip(*boundary)
        ax.plot(list(bx) + [bx[0]], list(by) + [by[0]], color="#444444", lw=1.2)
        ax.fill(bx, by, color="#F7F9FB", zorder=0)
    markers = {"vertical": ("o", PALETTE[0]), "directional": ("^", PALETTE[3]), "horizontal": ("s", PALETTE[1])}
    for w in wells:
        m, c = markers.get(w.get("type", "vertical"), ("o", PALETTE[0]))
        ax.plot(w["x"], w["y"], marker=m, ms=7, color=c, mec="white", mew=0.6, zorder=3)
        if w.get("name"):
            ax.annotate(w["name"], (w["x"], w["y"]), xytext=(4, 4), textcoords="offset points", fontsize=7.5)
    if pads:
        for p in pads:
            ax.add_patch(Circle((p["x"], p["y"]), p.get("r", 120), fill=False, ls="--", lw=0.9, ec=PALETTE[4]))
    ax.set_xlabel("东向 / m"); ax.set_ylabel("北向 / m"); ax.axis("equal")
    ax.grid(True, ls=":", lw=0.5)
    return _save(fig, path, title)

def network_topology(path, nodes, pipes, title=None):
    """nodes: {id:(x,y,label,kind)}；pipes: [(a,b,diameter)]"""
    _setup()
    fig, ax = plt.subplots(figsize=(7.0, 5.2))
    styles = {"well": ("o", PALETTE[0], 45), "station": ("s", PALETTE[1], 90), "plant": ("*", PALETTE[2], 180)}
    for nid, (x, y, label, kind) in nodes.items():
        m, c, s = styles.get(kind, ("o", PALETTE[0], 40))
        ax.scatter(x, y, marker=m, s=s, color=c, zorder=3, edgecolors="white")
        ax.annotate(label, (x, y), xytext=(5, 5), textcoords="offset points", fontsize=7.5)
    for p in pipes:
        a, b = p[0], p[1]; dia = p[2] if len(p) > 2 else 200
        x1, y1 = nodes[a][0], nodes[a][1]; x2, y2 = nodes[b][0], nodes[b][1]
        ax.plot([x1, x2], [y1, y2], color="#555555", lw=0.6 + dia / 300, zorder=1)
        if dia:
            ax.annotate("DN%d" % dia, ((x1 + x2) / 2, (y1 + y2) / 2), fontsize=6.5, color="#666666")
    ax.set_xlabel("东向 / m"); ax.set_ylabel("北向 / m"); ax.axis("equal"); ax.grid(True, ls=":", lw=0.5)
    return _save(fig, path, title)

def profile_plot(path, distance, pressure, temperature=None, title=None):
    _setup()
    fig, ax = plt.subplots(figsize=(7.0, 4.0))
    ax.plot(distance, pressure, color=PALETTE[0], lw=1.8, label="压力")
    _fmt(ax, "沿线距离 / km", "压力 / MPa")
    if temperature is not None:
        ax2 = ax.twinx()
        ax2.plot(distance, temperature, color=PALETTE[1], lw=1.5, ls="--", label="温度")
        ax2.set_ylabel("温度 / ℃"); ax2.spines["right"].set_visible(True)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = (ax2.get_legend_handles_labels() if temperature is not None else ([], []))
    ax.legend(h1 + h2, l1 + l2, frameon=False)
    return _save(fig, path, title)

# ---------------------------------------------------------------- 经济 / 管理
def tornado(path, labels, low, high, title=None, base=0):
    _setup()
    order = np.argsort([abs(h - l) for l, h in zip(low, high)])
    labels = [labels[i] for i in order]; low = [low[i] for i in order]; high = [high[i] for i in order]
    fig, ax = plt.subplots(figsize=(6.4, max(3.0, 0.45 * len(labels) + 1)))
    y = np.arange(len(labels))
    ax.barh(y, [l - base for l in low], color=PALETTE[1], alpha=0.85, label="下限")
    ax.barh(y, [h - base for h in high], color=PALETTE[0], alpha=0.85, label="上限")
    ax.axvline(0, color="#333333", lw=0.9)
    ax.set_yticks(y); ax.set_yticklabels(labels)
    ax.set_xlabel("NPV 变化 / 万元")
    ax.legend(frameon=False)
    ax.grid(True, axis="x", ls=":", lw=0.6)
    return _save(fig, path, title)

def cashflow(path, years, net, cumulative, title=None):
    _setup()
    fig, ax = plt.subplots(figsize=(7.0, 4.0))
    ax.bar(years, net, color=[PALETTE[0] if v >= 0 else PALETTE[1] for v in net], alpha=0.85, label="年净现金流")
    ax.plot(years, cumulative, color=PALETTE[3], lw=1.8, marker="o", ms=3, label="累计净现金流")
    ax.axhline(0, color="#333333", lw=0.8)
    _fmt(ax, "年份 / a", "金额 / 万元")
    ax.legend(frameon=False)
    return _save(fig, path, title)

def risk_matrix(path, items, title=None):
    """items: [{name, p, i}]，p/i 为 1–5。"""
    _setup()
    fig, ax = plt.subplots(figsize=(5.8, 5.0))
    for x in range(1, 6):
        for y in range(1, 6):
            score = x * y
            c = "#E2F0D9" if score <= 6 else ("#FFF2CC" if score <= 12 else "#FBE5D6")
            ax.add_patch(Rectangle((x - 0.5, y - 0.5), 1, 1, facecolor=c, edgecolor="white", lw=1.2))
    for k, it in enumerate(items):
        ax.scatter(it["p"], it["i"], s=80, color=PALETTE[k % len(PALETTE)], edgecolors="white", zorder=3)
        ax.annotate(it["name"], (it["p"], it["i"]), xytext=(5, 4), textcoords="offset points", fontsize=7.5)
    ax.set_xlim(0.5, 5.5); ax.set_ylim(0.5, 5.5)
    ax.set_xticks(range(1, 6)); ax.set_yticks(range(1, 6))
    ax.set_xlabel("发生可能性"); ax.set_ylabel("影响程度")
    return _save(fig, path, title)

def radar(path, categories, series, title=None, figsize=(5.6, 5.2)):
    _setup()
    n = len(categories)
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist(); ang += ang[:1]
    fig = plt.figure(figsize=figsize)
    ax = fig.add_subplot(111, polar=True)
    ax.set_theta_offset(np.pi / 2); ax.set_theta_direction(-1)
    for i, (k, v) in enumerate(series.items()):
        vals = list(v) + [v[0]]
        ax.plot(ang, vals, lw=1.7, marker="o", ms=4, color=PALETTE[i % len(PALETTE)], label=k)
        ax.fill(ang, vals, color=PALETTE[i % len(PALETTE)], alpha=0.10)
    ax.set_xticks(ang[:-1]); ax.set_xticklabels(categories, fontsize=9)
    ax.tick_params(axis="x", pad=8)
    ax.set_ylim(0, 5.5); ax.set_yticks([1, 2, 3, 4, 5])
    ax.set_yticklabels(["1", "2", "3", "4", "5"], fontsize=7, color="#666666")
    ax.grid(color="#999999", lw=0.5, alpha=0.55)
    ax.spines["polar"].set_linewidth(1.0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2, frameon=False)
    return _save(fig, path, title)

def histogram(path, values, xlabel, title=None, bins=18):
    """values: {label: [..]} 或 [..]"""
    _setup()
    fig, ax = plt.subplots(figsize=(5.8, 4.0))
    if isinstance(values, dict):
        for i, (k, v) in enumerate(values.items()):
            ax.hist(v, bins=bins, alpha=0.55, color=PALETTE[i % len(PALETTE)], label=k, edgecolor="white")
        ax.legend(frameon=False)
    else:
        ax.hist(values, bins=bins, color=PALETTE[0], alpha=0.8, edgecolor="white")
    _fmt(ax, xlabel, "频数")
    return _save(fig, path, title)

def contour_map(path, x, y, z, xlabel="东向 / m", ylabel="北向 / m", title=None, cbar_label="属性", wells=None):
    _setup()
    fig, ax = plt.subplots(figsize=(6.2, 5.0))
    cf = ax.contourf(x, y, z, levels=16, cmap="YlOrRd")
    cs = ax.contour(x, y, z, levels=8, colors="white", linewidths=0.5, alpha=0.7)
    ax.clabel(cs, fontsize=6, fmt="%.2f")
    cb = fig.colorbar(cf, ax=ax); cb.set_label(cbar_label)
    if wells:
        for w in wells:
            ax.plot(w[0], w[1], "o", ms=4, color="#333333")
            if len(w) > 2: ax.annotate(w[2], (w[0], w[1]), xytext=(3, 3), textcoords="offset points", fontsize=7)
    ax.set_xlim(float(np.min(x)), float(np.max(x)))
    ax.set_ylim(float(np.min(y)), float(np.max(y)))
    ax.set_xlabel(xlabel); ax.set_ylabel(ylabel)
    return _save(fig, path, title)

def pie_breakdown(path, labels, values, title=None):
    _setup()
    fig, ax = plt.subplots(figsize=(5.6, 4.4))
    wedges, texts, autotexts = ax.pie(values, labels=labels, autopct="%1.1f%%",
                                      colors=PALETTE[:len(values)], startangle=90,
                                      wedgeprops=dict(width=0.45, edgecolor="white"))
    for t in autotexts: t.set_fontsize(8)
    return _save(fig, path, title)


FIG_TYPES = {
    "flowchart": flowchart, "process_flow": process_flow, "strat_column": strat_column,
    "crossplot": crossplot, "relative_perm": relative_perm, "pressure_window": pressure_window,
    "well_trajectory": well_trajectory, "well_trajectory_3d": well_trajectory_3d, "casing_schematic": casing_schematic, "gantt": gantt,
    "sensitivity": sensitivity, "bar_compare": bar_compare, "production_forecast": production_forecast,
    "ipr": ipr, "well_pattern": well_pattern, "network_topology": network_topology,
    "profile_plot": profile_plot, "tornado": tornado, "cashflow": cashflow,
    "risk_matrix": risk_matrix, "radar": radar, "histogram": histogram,
    "contour_map": contour_map, "pie_breakdown": pie_breakdown,
}

def render(spec, out_path, strict=False):
    """strict 模式拒绝未识别参数；普通模式保持历史警告行为。"""
    spec = dict(spec)
    fn = FIG_TYPES[spec.pop("type")]
    accepted = set(inspect.signature(fn).parameters) - {"path"}
    dropped = [k for k in spec if k not in accepted]
    if dropped:
        if strict:
            raise ValueError("%s 不支持的参数: %s" % (fn.__name__, ", ".join(dropped)))
        print("WARN: %s 不支持的参数已忽略: %s" % (fn.__name__, ", ".join(dropped)))
        for k in dropped:
            spec.pop(k)
    return fn(out_path, **spec)
