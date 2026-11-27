#!/usr/bin/env python
"""make_cover.py —— 用样例 DEM 出一张现成封面图（高程分层设色 + 晕渲 + 经纬度刻度 + 图例）。"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib import font_manager
from matplotlib.colors import LightSource, LinearSegmentedColormap
import matplotlib.patheffects as pe

import _caption as C

FONT_LATIN = "Times New Roman"
FONT_CJK = "SimSun"
plt.rcParams["font.family"] = [FONT_LATIN, FONT_CJK, "DejaVu Serif"]
plt.rcParams["axes.unicode_minus"] = False

# 高程分层色带：低地绿 → 丘陵黄 → 山地褐 → 高山灰白（陆地制图常用配色）
HYPSO = LinearSegmentedColormap.from_list("hypso", [
    (0.00, "#2E7A4B"), (0.18, "#7CB342"), (0.38, "#D8CE6A"),
    (0.58, "#C79A62"), (0.78, "#8C6A4C"), (1.00, "#EDE7DF"),
])


def main(tif: str = "sample/dem_30m_wgs84.tif", out: str = "sample/cover.png") -> None:
    tif = Path(tif)
    with rasterio.open(tif) as ds:
        z = ds.read(1).astype("float32")
        b = ds.bounds
    z = np.where(z == -9999, np.nan, z)
    zmin, zmax = float(np.nanmin(z)), float(np.nanmax(z))
    print(f"高程 {zmin:.0f}–{zmax:.0f} m")

    # 按实际东西/南北跨度（米）定图像框的长宽比，避免留白
    w_m = (b.right - b.left) * 111320 * np.cos(np.deg2rad(b.bottom))
    h_m = (b.top - b.bottom) * 110574
    ratio = h_m / w_m

    map_h_in, fig_w = 5.2, 7.2
    cap_in, top_in, side_in = 1.60, 0.22, 0.60
    fig_h = map_h_in + cap_in + top_in
    fig = plt.figure(figsize=(fig_w, fig_h), dpi=120, facecolor="white")
    ax_h = map_h_in / fig_h
    ax_w = (map_h_in / ratio) / fig_w
    left, bottom = side_in / fig_w, cap_in / fig_h
    ax = fig.add_axes([left, bottom, ax_w, ax_h])

    ls = LightSource(azdeg=315, altdeg=42)
    rgb = ls.shade(np.nan_to_num(z, nan=zmin), cmap=HYPSO, vmin=zmin, vmax=zmax,
                   blend_mode="soft", vert_exag=3)
    ax.imshow(rgb, extent=(b.left, b.right, b.bottom, b.top), interpolation="nearest")

    ax.set_xticks(np.arange(np.ceil(b.left * 10) / 10, b.right, 0.1))
    ax.set_yticks(np.arange(np.ceil(b.bottom * 10) / 10, b.top, 0.1))
    ax.set_xticklabels([f"{t:.1f}°E" for t in ax.get_xticks()], fontsize=7)
    ax.set_yticklabels([f"{t:.1f}°N" for t in ax.get_yticks()], fontsize=7)
    ax.tick_params(length=2.5, width=0.6, colors="#33414F")
    for s in ax.spines.values():
        s.set_linewidth(0.9); s.set_color("#2B3A47")

    # 比例尺（约 10 km）
    km10 = 10000 / (111320 * np.cos(np.deg2rad((b.bottom + b.top) / 2)))
    x0, y0 = b.left + 0.02 * (b.right - b.left), b.bottom + 0.075 * (b.top - b.bottom)
    ax.plot([x0, x0 + km10], [y0, y0], color="#FFFFFF", lw=2.4, solid_capstyle="butt")
    ax.plot([x0, x0 + km10], [y0, y0], color="#22303D", lw=0.9, solid_capstyle="butt")
    ax.text(x0, y0 + 0.018 * (b.top - b.bottom), "10 km", fontsize=7.5, color="white",
            bbox=dict(fc="#22303D", ec="none", alpha=0.75, pad=1.6))

    # 指北针
    nx = b.right - 0.075 * (b.right - b.left)
    ny = b.top - 0.135 * (b.top - b.bottom)
    dh = 0.055 * (b.top - b.bottom)
    ax.annotate("", xy=(nx, ny + dh), xytext=(nx, ny),
                arrowprops=dict(arrowstyle="-|>", color="#12233A", lw=1.3, shrinkA=0, shrinkB=0),
                zorder=6)
    ax.text(nx, ny + dh * 1.12, "N", fontsize=8.5, ha="center", va="bottom",
            color="#12233A", weight="bold", zorder=6,
            bbox=dict(fc="white", ec="none", alpha=0.6, pad=1.2))

    for tx, ty, label in [(103.92, 31.03, "成都平原"), (103.74, 31.26, "龙门山")]:
        ax.text(tx, ty, label, fontsize=8.5, color="#12233A", ha="center", va="center",
                bbox=dict(fc="white", ec="none", alpha=0.55, pad=1.8),
                path_effects=[pe.withStroke(linewidth=1.2, foreground="white")])

    cax = fig.add_axes([left + ax_w + 0.115, bottom + ax_h * 0.05, 0.12 / fig_w, ax_h * 0.90])
    sm = plt.cm.ScalarMappable(cmap=HYPSO, norm=plt.Normalize(vmin=zmin, vmax=zmax))
    cb = fig.colorbar(sm, cax=cax)
    cb.ax.set_title("高程（m）", fontsize=8.5, pad=6)
    cb.ax.tick_params(labelsize=7.5, length=2.5)

    C.add_caption(
        fig, 1, "成都平原至龙门山 30 m 数字高程",
        ["数据为 Copernicus DEM GLO-30（ESA／欧盟 Copernicus 计划，开放许可），署名 © DLR e.V. 2010-2014 / ESA",
         f"范围 {b.left:.2f}—{b.right:.2f}°E、{b.bottom:.2f}—{b.top:.2f}°N，像元 1 弧秒（约 30 m），1800×1800 像元",
         "投影为 WGS 84 经纬度（EPSG:4326），包内另附 UTM 48N（EPSG:32648，单位米）版本",
         "分层设色叠加晕渲，光照方位 315°、高度角 42°、垂直夸张 3 倍，制图日期 2026-11-27",
         "示意制图，非标准地图，不含审图号"],
        lb=0.05, rb=0.95, pad=0.14)

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=120, facecolor="white")
    plt.close(fig)
    print("写出", out)


if __name__ == "__main__":
    import sys
    main(*(sys.argv[1:] or []))






