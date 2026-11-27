#!/usr/bin/env python
"""fetch_dem.py —— 按经纬度范围，从公开的 Copernicus DEM 30 m 里裁一块高程出来。

依赖：rasterio（自带 GDAL 的 /vsicurl），不需要装 GDAL。
特性：只按窗口读取，不下载整幅 1°×1° 瓦片；跨 1° 线自动拼多块；可选输出 UTM 版与晕渲图。

用法：
    python fetch_dem.py --bbox 104.02 30.55 104.30 30.85 --out out
    python fetch_dem.py --city chengdu --out out
    python fetch_dem.py --city chengdu --out out --utm 48 --hillshade

数据：Copernicus DEM GLO-30（ESA / 欧盟 Copernicus 计划），开放许可、可商用；
署名 "© DLR e.V. 2010-2014 / ESA, Copernicus DEM"。
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import calculate_default_transform, reproject
from rasterio.windows import Window

BASE = "https://copernicus-dem-30m.s3.amazonaws.com"
RES = 1.0 / 3600.0          # Copernicus DEM 30 m = 1 弧秒
CITIES = {
    "chengdu": (104.02, 30.55, 104.30, 30.85),
    "mianyang": (104.55, 31.35, 104.85, 31.60),
    "beijing": (116.20, 39.75, 116.55, 40.05),
    "shanghai": (121.30, 31.10, 121.60, 31.35),
}


def tile_url(lon: int, lat: int) -> str:
    ns = "N" if lat >= 0 else "S"
    ew = "E" if lon >= 0 else "W"
    stem = f"Copernicus_DSM_COG_10_{ns}{abs(lat):02d}_00_{ew}{abs(lon):03d}_00_DEM"
    return f"{BASE}/{stem}/{stem}.tif"


def snap(v: float, up: bool) -> float:
    """把坐标吸附到 1/3600° 的网格上，保证输出网格干净。"""
    k = math.ceil(v / RES) if up else math.floor(v / RES)
    return k * RES


def fetch(bbox, out: Path, utm: int | None, hillshade: bool) -> Path:
    lon0, lat0, lon1, lat1 = bbox
    x0, y0 = snap(lon0, up=False), snap(lat0, up=False)
    x1, y1 = snap(lon1, up=True), snap(lat1, up=True)
    width = int(round((x1 - x0) / RES))
    height = int(round((y1 - y0) / RES))
    grid = np.full((height, width), np.nan, dtype="float32")
    transform = from_origin(x0, y1, RES, RES)

    filled = False
    for lat in range(math.floor(y0), math.floor(y1) + 1):
        for lon in range(math.floor(x0), math.floor(x1) + 1):
            url = tile_url(lon, lat)
            try:
                with rasterio.open(url) as ds:
                    tb = ds.bounds
                    nod = ds.nodata
                    # 瓦片与目标范围的交集（各边取交），全部按 1/3600° 网格对齐
                    il, ib = max(x0, tb.left), max(y0, tb.bottom)
                    ir, it = min(x1, tb.right), min(y1, tb.top)
                    if ir <= il or it <= ib:
                        continue
                    col_off = int(round((il - tb.left) / RES))
                    row_off = int(round((tb.top - it) / RES))
                    win = Window(col_off, row_off,
                                 int(round((ir - il) / RES)), int(round((it - ib) / RES)))
                    data = ds.read(1, window=win).astype("float32")
            except Exception as exc:                       # 海洋/极区没有瓦片，跳过
                print(f"  跳过 {url.split('/')[-1]}: {type(exc).__name__}")
                continue

            if nod is not None:
                data = np.where(data == nod, np.nan, data)
            # 这块瓦片在目标网格里的行列偏移
            col = int(round((il - x0) / RES))
            row = int(round((y1 - it) / RES))
            r1, c1 = row + data.shape[0], col + data.shape[1]
            r0_, c0_ = max(row, 0), max(col, 0)
            r1_, c1_ = min(r1, height), min(c1, width)
            if r1_ <= r0_ or c1_ <= c0_:
                continue
            src = data[r0_ - row:r1_ - row, c0_ - col:c1_ - col]
            grid[r0_:r1_, c0_:c1_] = src
            filled = True
            print(f"  拼接 {url.split('/')[-1]} -> {src.shape} @ row{row} col{col}")

    if not filled:
        raise SystemExit("范围内没有 DEM 瓦片（可能全是海洋/极区），换个 bbox 试试")

    out.mkdir(parents=True, exist_ok=True)
    prof = dict(driver="GTiff", height=height, width=width, count=1, dtype="float32",
                crs="EPSG:4326", transform=transform, nodata=-9999,
                compress="deflate", tiled=True, predictor=2)
    dst = out / "dem_30m_wgs84.tif"
    data = np.where(np.isfinite(grid), grid, -9999).astype("float32")
    with rasterio.open(dst, "w", **prof) as f:
        f.write(data, 1)
    print(f"写出 {dst}  {width}×{height} px，{dst.stat().st_size/1e6:.1f} MB")

    if utm:
        epsg = 32600 + utm if lat0 >= 0 else 32700 + utm
        t, w, h = calculate_default_transform("EPSG:4326", f"EPSG:{epsg}", width, height,
                                              left=x0, bottom=y0, right=x1, top=y1, resolution=(30, 30))
        utm_arr = np.full((h, w), -9999, dtype="float32")
        reproject(data, utm_arr, src_transform=transform, src_crs="EPSG:4326",
                  dst_transform=t, dst_crs=f"EPSG:{epsg}", dst_nodata=-9999,
                  resampling=Resampling.bilinear)
        p2 = dict(prof); p2.update(transform=t, width=w, height=h, crs=f"EPSG:{epsg}")
        dst2 = out / "dem_30m_utm.tif"
        with rasterio.open(dst2, "w", **p2) as f:
            f.write(utm_arr, 1)
        print(f"写出 {dst2}  {w}×{h} px（EPSG:{epsg}，单位米）")

    if hillshade:
        _hillshade(data, transform, out / "dem_hillshade.png")
        print(f"写出 {out / 'dem_hillshade.png'}")
    return dst


def _hillshade(data: np.ndarray, transform, png: Path) -> None:
    """简单晕渲：按坡度坡向算光照，不用 gdaldem 也能出。"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    arr = np.where(data == -9999, np.nan, data)
    dy, dx = np.gradient(np.nan_to_num(arr, nan=np.nanmean(arr)))
    slope = np.pi / 2 - np.arctan(np.hypot(dx / RES, dy / RES))
    aspect = np.arctan2(-dx, dy)
    az, alt = np.radians(315), np.radians(45)
    shade = np.sin(alt) * np.sin(slope) + np.cos(alt) * np.cos(slope) * np.cos(az - aspect)
    fig, ax = plt.subplots(figsize=(8, 8 * arr.shape[0] / arr.shape[1]), dpi=150)
    ax.imshow(shade, cmap="gray", vmin=-0.2, vmax=1.2)
    ax.set_axis_off()
    fig.savefig(png, bbox_inches="tight", pad_inches=0)
    plt.close(fig)


def main(argv=None):
    p = argparse.ArgumentParser(description="按 bbox 裁剪 Copernicus DEM 30 m 高程数据")
    p.add_argument("--bbox", nargs=4, type=float, metavar=("LON_MIN", "LAT_MIN", "LON_MAX", "LAT_MAX"))
    p.add_argument("--city", choices=sorted(CITIES), help="用内置城市范围")
    p.add_argument("--out", default="out")
    p.add_argument("--utm", type=int, default=None, help="同时输出 UTM 版，填带号（成都=48）")
    p.add_argument("--hillshade", action="store_true", help="顺带出晕渲图 PNG")
    a = p.parse_args(argv)

    bbox = tuple(a.bbox) if a.bbox else (CITIES[a.city] if a.city else None)
    if not bbox:
        p.error("要么给 --bbox，要么给 --city")
    if not (bbox[0] < bbox[2] and bbox[1] < bbox[3]):
        p.error("bbox 顺序应为 lon_min lat_min lon_max lat_max")

    dst = fetch(bbox, Path(a.out), a.utm, a.hillshade)
    print("完成：", dst)


if __name__ == "__main__":
    main()
