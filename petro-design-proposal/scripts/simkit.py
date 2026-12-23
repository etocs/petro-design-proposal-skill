# -*- coding: utf-8 -*-
"""simkit — 仿真/数值模拟风格图件。

用于布局练习，生成接近软件出图风格的合成演示图：
三维地质模型、压力/饱和度场、裂缝网络、压裂裂缝、井周应力、微地震、历史拟合等。
所有图为示意而非真实模拟结果；每张输出自动标注“合成示意 · 非数值模拟结果”。
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import cm, colors, patches
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401
from figkit import _setup, _save as _save_plot, PALETTE


def _save(fig, path, title=None):
    # The stamp belongs on the image itself as well as any Word caption.
    fig.text(0.5, 0.015, "合成示意 · 非数值模拟结果 / SYNTHETIC ILLUSTRATION",
             ha="center", va="bottom", color="#9B1C1C", fontsize=9, fontweight="bold")
    return _save_plot(fig, path, title)


def _grid(nx=60, ny=60, lx=6000.0, ly=4000.0):
    x = np.linspace(0, lx, nx)
    y = np.linspace(0, ly, ny)
    return np.meshgrid(x, y)


def _well_xy(wells):
    return [(w.get("x", 0), w.get("y", 0), w.get("type", "producer"), w.get("name", "")) for w in wells]


def reservoir_model_3d(path, layers=None, wells=None, nx=48, ny=36, lx=6000, ly=4000,
                       seed=7, title=None, figsize=(7.2, 5.4)):
    """三维地质模型：顶面 + 两个侧剖面组成的 block，属性着色。"""
    _setup()
    rng = np.random.default_rng(seed)
    X, Y = _grid(nx, ny, lx, ly)
    top = 3900.0
    bot = 4950.0
    Zt = top + 35 * np.sin(X / 900) * np.cos(Y / 1100) + 10 * rng.normal(size=X.shape)
    prop_t = 4.5 + 3.4 * np.sin(X / 1500) * np.cos(Y / 1300) + 0.7 * rng.normal(size=X.shape)
    cmap = cm.get_cmap("turbo")
    norm = colors.Normalize(vmin=2, vmax=12)
    fig = plt.figure(figsize=figsize)
    ax = fig.add_subplot(111, projection="3d")
    ax.plot_surface(X, Y, Zt, facecolors=cmap(norm(prop_t)), rstride=2, cstride=2,
                    linewidth=0, antialiased=True, shade=False, alpha=0.95)
    # y=0 侧剖面
    xs = np.linspace(0, lx, nx)
    zs = np.linspace(top, bot, 36)
    XS, ZS = np.meshgrid(xs, zs)
    ps = 3.0 + 7.0 * np.exp(-((ZS - 4350) / 260) ** 2) * (0.7 + 0.3 * np.sin(XS / 1200))
    ax.plot_surface(XS, np.zeros_like(XS), ZS, facecolors=cmap(norm(ps)),
                    rstride=2, cstride=2, linewidth=0, shade=False, alpha=0.92)
    # x=0 侧剖面
    ys = np.linspace(0, ly, ny)
    YS, ZS2 = np.meshgrid(ys, zs)
    ps2 = 3.0 + 7.0 * np.exp(-((ZS2 - 4400) / 280) ** 2) * (0.65 + 0.35 * np.cos(YS / 900))
    ax.plot_surface(np.zeros_like(YS), YS, ZS2, facecolors=cmap(norm(ps2)),
                    rstride=2, cstride=2, linewidth=0, shade=False, alpha=0.92)
    for w in (wells or []):
        x, y = w.get("x", 0), w.get("y", 0)
        ax.plot([x, x], [y, y], [top - 120, bot + 60], color="black", lw=1.1)
        ax.text(x, y, top - 160, w.get("name", ""), fontsize=6.5)
    ax.set_xlabel("E / m"); ax.set_ylabel("N / m"); ax.set_zlabel("深度 / m")
    ax.set_zlim(5150, 3800)
    ax.view_init(elev=22, azim=-58)
    ax.set_box_aspect((1.5, 1.0, 0.42))
    sm = cm.ScalarMappable(norm=norm, cmap=cmap)
    cb = fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.55, pad=0.06)
    cb.set_label("孔隙度 / %")
    return _save(fig, path, title)


def property_section(path, layers=None, faults=None, wells=None, seed=11, title=None, figsize=(7.4, 4.4)):
    """属性剖面：地层 + 属性热图 + 断层 + 井。"""
    _setup()
    rng = np.random.default_rng(seed)
    x = np.linspace(0, 6000, 240)
    z = np.linspace(3600, 5100, 220)
    X, Z = np.meshgrid(x, z)
    # 储层属性（受构造与相带控制）
    prop = 3.0 + 5.0 * np.exp(-((Z - 4400) / 260) ** 2) * (0.6 + 0.4 * np.sin(X / 1100)) \
        + 0.9 * rng.normal(size=X.shape)
    fig, ax = plt.subplots(figsize=figsize)
    im = ax.imshow(prop, extent=[0, 6000, 5100, 3600], aspect="auto", cmap="turbo", alpha=0.92)
    for name, top, bot in (layers or [("MK1", 3900, 4320), ("MK2", 4320, 4680), ("MK3", 4680, 4950)]):
        ax.axhline(top, color="black", lw=0.8)
        ax.axhline(bot, color="black", lw=0.8)
        ax.text(60, (top + bot) / 2, name, fontsize=8, va="center",
                bbox=dict(facecolor="white", alpha=0.7, edgecolor="none"))
    for f in (faults or []):
        ax.plot([f.get("x", 3000), f.get("x", 3000) + 280], [f.get("top", 3600), f.get("bot", 5100)],
                color="white", lw=2.0, ls="--")
    for w in (wells or []):
        ax.plot([w.get("x", 0)] * 2, [w.get("top", 3600), w.get("bot", 4950)], color="black", lw=1.2)
        ax.text(w.get("x", 0) + 40, 3650, w.get("name", ""), fontsize=7)
    cb = fig.colorbar(im, ax=ax, pad=0.02)
    cb.set_label("孔隙度 / %")
    ax.set_xlabel("距离 / m"); ax.set_ylabel("深度 / m")
    return _save(fig, path, title)


def pressure_field(path, wells=None, nx=160, ny=120, lx=6000, ly=4000, seed=3,
                   title=None, figsize=(7.2, 4.8)):
    """气藏压力场 + 流线（类 CMG 压力分布图）。"""
    _setup()
    rng = np.random.default_rng(seed)
    X, Y = _grid(nx, ny, lx, ly)
    P = 32 + 0.0012 * Y + 0.15 * rng.normal(size=X.shape)
    for w in (wells or []):
        x0, y0, kind, _ = w if isinstance(w, tuple) else (w.get("x", 0), w.get("y", 0), w.get("type", "producer"), "")
        r2 = (X - x0) ** 2 + (Y - y0) ** 2
        q = -1.8 if kind == "producer" else 1.2
        P += q * np.exp(-r2 / (2 * 420 ** 2))
    fig, ax = plt.subplots(figsize=figsize)
    cf = ax.contourf(X, Y, P, levels=22, cmap="turbo")
    cs = ax.contour(X, Y, P, levels=10, colors="black", linewidths=0.45, alpha=0.55)
    ax.clabel(cs, fontsize=6, fmt="%.1f")
    gy, gx = np.gradient(P)
    ax.streamplot(X, Y, -gx, -gy, color="white", linewidth=0.6, density=1.1, arrowsize=0.7)
    for w in (wells or []):
        x0, y0, kind = (w if isinstance(w, tuple) else (w["x"], w["y"], w.get("type", "producer")))[:3]
        mk, c = ("v", "black") if kind == "producer" else ("^", "white")
        ax.plot(x0, y0, marker=mk, ms=7, mfc=c, mec="black", mew=0.8)
    cb = fig.colorbar(cf, ax=ax, pad=0.02)
    cb.set_label("地层压力 / MPa")
    ax.set_xlabel("E / m"); ax.set_ylabel("N / m"); ax.set_aspect("equal")
    return _save(fig, path, title)


def saturation_field(path, wells=None, title=None, figsize=(7.2, 4.8)):
    """含气饱和度场与驱替前缘。"""
    _setup()
    X, Y = _grid(160, 120)
    Sg = 0.35 + 0.35 * (Y / 4000) + 0.06 * np.sin(X / 700)
    for w in (wells or []):
        x0, y0 = (w.get("x", 0), w.get("y", 0)) if isinstance(w, dict) else w[:2]
        Sg -= 0.12 * np.exp(-((X - x0) ** 2 + (Y - y0) ** 2) / (2 * 380 ** 2))
    Sg = np.clip(Sg, 0.15, 0.85)
    fig, ax = plt.subplots(figsize=figsize)
    cf = ax.contourf(X, Y, Sg, levels=20, cmap="turbo")
    ax.contour(X, Y, Sg, levels=[0.4, 0.5, 0.6, 0.7], colors="black", linewidths=0.7)
    for w in (wells or []):
        x0, y0 = (w.get("x", 0), w.get("y", 0)) if isinstance(w, dict) else w[:2]
        ax.plot(x0, y0, "o", ms=6, mfc="white", mec="black")
    cb = fig.colorbar(cf, ax=ax, pad=0.02); cb.set_label("含气饱和度")
    ax.set_xlabel("E / m"); ax.set_ylabel("N / m"); ax.set_aspect("equal")
    return _save(fig, path, title)


def dfn(path, n=150, lx=6000, ly=4000, seed=5, title=None, figsize=(6.8, 5.2)):
    """离散裂缝网络：长度幂律、方位分组、开度着色，附玫瑰图。"""
    _setup()
    rng = np.random.default_rng(seed)
    fig, ax = plt.subplots(figsize=figsize)
    angles, lengths, aps = [], [], []
    for i in range(n):
        x, y = rng.uniform(0, lx), rng.uniform(0, ly)
        ang = rng.normal(35, 18) if rng.random() < 0.7 else rng.normal(115, 12)
        ln = rng.lognormal(5.2, 0.55)
        ap = rng.lognormal(-1.1, 0.45)
        dx, dy = np.cos(np.radians(ang)) * ln / 2, np.sin(np.radians(ang)) * ln / 2
        ax.plot([x - dx, x + dx], [y - dy, y + dy], color=cm.turbo(min(ap / 0.8, 0.95)),
                lw=0.6 + ap * 3.2, alpha=0.85, solid_capstyle="round")
        angles.append(ang % 180); lengths.append(ln); aps.append(ap)
    ax.set_xlim(0, lx); ax.set_ylim(0, ly); ax.set_aspect("equal")
    ax.set_xlabel("E / m"); ax.set_ylabel("N / m")
    axr = fig.add_axes([0.64, 0.14, 0.22, 0.22], projection="polar")
    axr.hist(np.radians(angles), bins=18, color=PALETTE[2], alpha=0.8)
    axr.set_yticklabels([]); axr.set_xticklabels([])
    axr.set_title("裂缝方位", fontsize=7.5, pad=2)
    sm = cm.ScalarMappable(norm=colors.Normalize(0, 0.8), cmap="turbo")
    cb = fig.colorbar(sm, ax=ax, pad=0.02, shrink=0.75)
    cb.set_label("开度 / mm")
    return _save(fig, path, title)


def fracture_geometry(path, stages=16, half_len=120, height=60, title=None, figsize=(7.2, 4.6)):
    """分段压裂裂缝宽度/铺砂浓度场（类 Meyer 输出）。"""
    _setup()
    x = np.linspace(0, stages * 55, 700)
    z = np.linspace(-height, height, 220)
    X, Z = np.meshgrid(x, z)
    W = np.zeros_like(X)
    for s in range(stages):
        x0 = 40 + s * 55
        sigx = half_len / 2.6
        W += np.exp(-((X - x0) ** 2 / (2 * sigx ** 2) + Z ** 2 / (2 * (height / 2.8) ** 2)))
    W = W / W.max() * 0.012  # m
    fig, ax = plt.subplots(figsize=figsize)
    cf = ax.contourf(x, z, W * 1000, levels=24, cmap="turbo")
    ax.contour(x, z, W * 1000, levels=8, colors="black", linewidths=0.4, alpha=0.5)
    ax.axhline(0, color="black", lw=2.2)
    for s in range(stages):
        ax.plot(40 + s * 55, 0, "|", color="white", ms=10, mew=1.4)
    cb = fig.colorbar(cf, ax=ax, pad=0.02); cb.set_label("裂缝宽度 / mm")
    ax.set_xlabel("水平段位置 / m"); ax.set_ylabel("缝高 / m")
    return _save(fig, path, title)


def fracture_3d(path, stages=12, title=None, figsize=(7.0, 5.2)):
    """三维裂缝面：沿水平井的分段裂缝，宽度着色。"""
    _setup()
    fig = plt.figure(figsize=figsize)
    ax = fig.add_subplot(111, projection="3d")
    norm = colors.Normalize(0, 12)
    cmap = cm.get_cmap("turbo")
    for s in range(stages):
        x0 = 200 + s * 180
        y = np.linspace(-140, 140, 30)
        z = np.linspace(-70, 70, 30)
        Y, Z = np.meshgrid(y, z)
        X = np.full_like(Y, x0) + 6 * np.sin(Y / 40) * np.exp(-Z ** 2 / 4000)
        W = 10 * np.exp(-(Y ** 2 / 6000 + Z ** 2 / 1800))
        ax.plot_surface(X, Y, Z, facecolors=cmap(norm(W)), rstride=1, cstride=1,
                        linewidth=0, alpha=0.9, shade=False)
    ax.plot(np.linspace(0, 2400, 50), np.zeros(50), np.zeros(50), color="black", lw=2.4)
    ax.set_xlabel("井筒 / m"); ax.set_ylabel("缝宽方向 / m"); ax.set_zlabel("缝高 / m")
    ax.view_init(elev=22, azim=-62)
    ax.set_box_aspect((2.2, 1, 0.6))
    sm = cm.ScalarMappable(norm=norm, cmap=cmap)
    cb = fig.colorbar(sm, ax=ax, shrink=0.55, pad=0.08); cb.set_label("导流能力 / (D·cm)")
    return _save(fig, path, title)


def stress_borehole(path, shmax=95, shmin=68, pw=55, strength=120, title=None, figsize=(5.4, 5.0)):
    """井周应力场（Kirsch 解）与破坏区。"""
    _setup()
    n = 400
    x = np.linspace(-3, 3, n); y = np.linspace(-3, 3, n)
    X, Y = np.meshgrid(x, y)
    R = 0.35
    r = np.hypot(X, Y); th = np.arctan2(Y, X)
    r = np.maximum(r, R)
    sth = (shmax + shmin) / 2 * (1 + R ** 2 / r ** 2) - \
          (shmax - shmin) / 2 * (1 + 3 * R ** 4 / r ** 4) * np.cos(2 * th) - pw * R ** 2 / r ** 2
    sth = np.where(np.hypot(X, Y) < R, np.nan, sth)
    fig, ax = plt.subplots(figsize=figsize)
    cf = ax.contourf(X, Y, sth, levels=24, cmap="turbo")
    ax.contour(X, Y, sth, levels=10, colors="black", linewidths=0.4, alpha=0.5)
    ax.add_patch(patches.Circle((0, 0), R, facecolor="white", edgecolor="black", lw=1.2))
    br = np.where(sth > strength, 1, np.nan)
    ax.contourf(X, Y, br, levels=[0.5, 1.5], colors=["none"], hatches=["///"], alpha=0)
    cb = fig.colorbar(cf, ax=ax, pad=0.02); cb.set_label("周向应力 / MPa")
    ax.set_xlabel("距井轴 / m"); ax.set_ylabel("距井轴 / m"); ax.set_aspect("equal")
    return _save(fig, path, title)


def microseismic(path, events=280, title=None, figsize=(6.4, 5.2), seed=4):
    """微地震事件云：颜色为时间，大小为震级。"""
    _setup()
    rng = np.random.default_rng(seed)
    t = rng.uniform(0, 1, events)
    x = 200 + 2200 * t + rng.normal(0, 35, events)
    y = rng.normal(0, 90, events) * (0.5 + t)
    z = -4200 + rng.normal(0, 55, events)
    mag = rng.uniform(0.2, 1.8, events)
    fig = plt.figure(figsize=figsize)
    ax = fig.add_subplot(111, projection="3d")
    sc = ax.scatter(x, y, z, c=t, s=8 + mag * 22, cmap="turbo", alpha=0.75, edgecolors="none")
    ax.plot(np.linspace(0, 2600, 50), np.zeros(50), np.full(50, -4200), color="black", lw=2)
    ax.set_xlabel("沿井 / m"); ax.set_ylabel("横向 / m"); ax.set_zlabel("深度 / m")
    ax.view_init(elev=18, azim=-60)
    ax.set_box_aspect((2.0, 1.0, 0.5))
    cb = fig.colorbar(sc, ax=ax, shrink=0.55, pad=0.08); cb.set_label("压裂时间（归一化）")
    return _save(fig, path, title)


def history_match(path, years=None, title=None, figsize=(7.2, 5.2), seed=6):
    """历史拟合四联图：产气、产水、压力、误差。"""
    _setup()
    rng = np.random.default_rng(seed)
    years = np.asarray(years or list(range(1, 13)), float)
    gas_sim = 12 + 9 * np.exp(-((years - 4) / 4.5) ** 2) + 0.4 * years
    gas_obs = gas_sim * (1 + rng.normal(0, 0.035, len(years)))
    wat_sim = 8 + 2.2 * years + 0.25 * years ** 2
    wat_obs = wat_sim * (1 + rng.normal(0, 0.06, len(years)))
    p_sim = 42 - 1.5 * years
    p_obs = p_sim + rng.normal(0, 0.35, len(years))
    fig, axs = plt.subplots(2, 2, figsize=figsize)
    ax = axs[0, 0]
    ax.plot(years, gas_sim, "-", color=PALETTE[1], label="模拟")
    ax.plot(years, gas_obs, "o", mfc="none", color=PALETTE[0], label="实测")
    ax.set_ylabel("产气量 / (10$^4$ m$^3$·d$^{-1}$)"); ax.legend(loc="best")
    ax = axs[0, 1]
    ax.plot(years, wat_sim, "-", color=PALETTE[1], label="模拟")
    ax.plot(years, wat_obs, "s", mfc="none", color=PALETTE[0], label="实测")
    ax.set_ylabel("产水量 / (m$^3$·d$^{-1}$)"); ax.legend(loc="best")
    ax = axs[1, 0]
    ax.plot(years, p_sim, "-", color=PALETTE[1], label="模拟")
    ax.plot(years, p_obs, "^", mfc="none", color=PALETTE[0], label="实测")
    ax.set_xlabel("生产时间 / a"); ax.set_ylabel("地层压力 / MPa"); ax.legend(loc="best")
    ax = axs[1, 1]
    err = (gas_obs - gas_sim) / gas_sim * 100
    ax.bar(years, err, width=0.55, color=PALETTE[2], alpha=0.85)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_xlabel("生产时间 / a"); ax.set_ylabel("产气误差 / %")
    ax.text(0.02, 0.04, "MAPE = %.2f%%" % np.mean(np.abs(err)), transform=ax.transAxes,
            fontsize=8, va="bottom",
            bbox=dict(facecolor="white", alpha=0.8, edgecolor="none", pad=1.5))
    fig.tight_layout()
    return _save(fig, path, title)


def flow_regime(path, points=None, title=None, figsize=(6.6, 4.6)):
    """多相流流型图（类 OLGA 流型图）。"""
    _setup()
    vg = np.logspace(-2, 2.2, 300)
    vl = np.logspace(-2, 1.8, 300)
    VG, VL = np.meshgrid(vg, vl)
    # 经验分界（示意）
    bubbly = VL > 0.6 * VG ** 0.35
    slug = (VL <= 0.6 * VG ** 0.35) & (VG < 6) & (VL > 0.03)
    churn = (VG >= 6) & (VG < 18) & (VL > 0.02)
    annular = VG >= 18
    Z = np.zeros_like(VG)
    Z[bubbly] = 1; Z[slug] = 2; Z[churn] = 3; Z[annular] = 4
    fig, ax = plt.subplots(figsize=figsize)
    cmap = colors.ListedColormap(["#DDEBF7", "#FFF2CC", "#FCE4D6", "#E2EFDA"])
    ax.contourf(VG, VL, Z, levels=[0.5, 1.5, 2.5, 3.5, 4.5], cmap=cmap)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("气相表观速度 / (m·s$^{-1}$)"); ax.set_ylabel("液相表观速度 / (m·s$^{-1}$)")
    for x, y, t in ((0.05, 0.8, "泡状流"), (1.2, 0.4, "段塞流"), (9, 0.2, "搅动流"), (35, 0.15, "环状流")):
        ax.text(x, y, t, fontsize=9, ha="center")
    for p in (points or []):
        ax.plot(p[0], p[1], "o", ms=8, mfc="white", mec="black", mew=1.2)
    return _save(fig, path, title)


def temperature_profile(path, depth=None, rates=None, title=None, figsize=(5.4, 4.8)):
    """井筒温度剖面：地温梯度 + 不同产量。"""
    _setup()
    z = np.asarray(depth if depth is not None else np.linspace(0, 4800, 120))
    geo = 25 + 0.028 * z
    fig, ax = plt.subplots(figsize=figsize)
    ax.plot(geo, z, "--", color=PALETTE[0], lw=1.2, label="地温")
    for i, q in enumerate(rates or [10, 20, 30]):
        T = geo - (q / 30) * 18 * np.exp(-((z - 4400) / 1200) ** 2)
        ax.plot(T, z, "-", color=PALETTE[1 + i], lw=1.6, label="%d×10$^4$ m$^3$·d$^{-1}$" % q)
    ax.invert_yaxis()
    ax.set_xlabel("温度 / ℃"); ax.set_ylabel("深度 / m"); ax.legend(loc="best")
    return _save(fig, path, title)


def response_surface(path, title=None, figsize=(6.6, 5.0)):
    """参数响应面：井距—水平段长—NPV。"""
    _setup()
    x = np.linspace(600, 1200, 40)
    y = np.linspace(800, 1600, 40)
    X, Y = np.meshgrid(x, y)
    Z = 8.2 + 2.8 * np.exp(-((X - 820) ** 2 / 90000 + (Y - 1200) ** 2 / 250000)) - 0.0007 * (X - 820) ** 2 / 100
    fig = plt.figure(figsize=figsize)
    ax = fig.add_subplot(111, projection="3d")
    surf = ax.plot_surface(X, Y, Z, cmap="turbo", linewidth=0, alpha=0.92, antialiased=True)
    ax.contour(X, Y, Z, zdir="z", offset=Z.min() - 0.4, levels=10, cmap="turbo")
    ax.set_xlabel("井距 / m"); ax.set_ylabel("水平段长 / m"); ax.set_zlabel("NPV / 亿元")
    ax.view_init(elev=28, azim=-55)
    cb = fig.colorbar(surf, ax=ax, shrink=0.55, pad=0.08); cb.set_label("NPV / 亿元")
    return _save(fig, path, title)


def pvt_envelope(path, title=None, figsize=(5.4, 4.6)):
    """相包络线与生产工作点。"""
    _setup()
    T = np.linspace(20, 160, 300)
    P = 45 - 0.0022 * (T - 95) ** 2
    P = np.clip(P, 2, None)
    fig, ax = plt.subplots(figsize=figsize)
    ax.plot(T, P, color=PALETTE[2], lw=1.8)
    ax.fill_between(T, 2, P, color="#DDEBF7", alpha=0.6)
    ax.plot([142], [48], "o", ms=8, mfc="white", mec=PALETTE[1], mew=1.4)
    ax.annotate("井底", (142, 48), xytext=(8, 8), textcoords="offset points", fontsize=8)
    ax.set_xlabel("温度 / ℃"); ax.set_ylabel("压力 / MPa")
    ax.text(60, 20, "两相区", fontsize=9, color="#555555")
    return _save(fig, path, title)


def network_pressure(path, nodes=None, pipes=None, title=None, figsize=(7.0, 5.0)):
    """管网压力分布图：管段按压力着色，节点为站场。"""
    _setup()
    nodes = nodes or {
        "W1": (500, 3000, "井", "producer"), "W2": (1500, 3200, "井", "producer"),
        "W3": (2500, 2800, "井", "producer"), "W4": (3500, 3100, "井", "producer"),
        "S1": (2000, 1800, "集气站", "station"), "P1": (4200, 900, "处理厂", "plant"),
    }
    pipes = pipes or [("W1", "S1"), ("W2", "S1"), ("W3", "S1"), ("W4", "S1"), ("S1", "P1")]
    fig, ax = plt.subplots(figsize=figsize)
    segs, pres = [], []
    for a, b in pipes:
        x1, y1 = nodes[a][:2]; x2, y2 = nodes[b][:2]
        segs.append([(x1, y1), (x2, y2)])
        pres.append(nodes[a][0] / 1000 + 20)
    lc = matplotlib.collections.LineCollection(segs, cmap="turbo", linewidths=3.0)
    lc.set_array(np.array(pres)); ax.add_collection(lc)
    for k, v in nodes.items():
        x, y, lab, kind = v
        mk = {"producer": "o", "station": "s", "plant": "*"}[kind]
        ax.plot(x, y, marker=mk, ms=10 if kind != "plant" else 18, mfc="white", mec="black")
        ax.annotate(lab, (x, y), xytext=(6, 6), textcoords="offset points", fontsize=8)
    cb = fig.colorbar(lc, ax=ax, pad=0.02); cb.set_label("管段起点压力 / MPa")
    ax.set_xlim(0, 5000); ax.set_ylim(0, 4000); ax.set_aspect("equal")
    ax.set_xlabel("E / m"); ax.set_ylabel("N / m")
    return _save(fig, path, title)


SIM_TYPES = {
    "reservoir_model_3d": reservoir_model_3d, "property_section": property_section,
    "pressure_field": pressure_field, "saturation_field": saturation_field,
    "dfn": dfn, "fracture_geometry": fracture_geometry, "fracture_3d": fracture_3d,
    "stress_borehole": stress_borehole, "microseismic": microseismic,
    "history_match": history_match, "flow_regime": flow_regime,
    "temperature_profile": temperature_profile, "response_surface": response_surface,
    "pvt_envelope": pvt_envelope, "network_pressure": network_pressure,
}


def render(spec, out_path):
    import inspect
    spec = dict(spec)
    fn = SIM_TYPES[spec.pop("type")]
    accepted = set(inspect.signature(fn).parameters)
    for k in [k for k in spec if k not in accepted]:
        print("WARN: %s 不支持的参数已忽略: %s" % (fn.__name__, k))
        spec.pop(k)
    return fn(out_path, **spec)
