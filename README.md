# DEM 高程数据 30 m · 获取工具包

按经纬度范围，一条命令从 **Copernicus DEM GLO-30** 裁一块 30 m 高程出来；附成都平原—龙门山成品样例（高程 **502–4495 m**）。

## 内容

| 文件 | 说明 |
|---|---|
| `fetch_dem.py` | 主脚本：输入 bbox 自动裁剪，只读需要的块，支持跨 1° 拼图、UTM 投影、晕渲 |
| `make_cover.py` | 出图：分层设色 + 晕渲 + 图例 + 比例尺 |
| `一键生成成都样例.cmd` | Windows 双击即跑（自动装依赖） |
| `sample/dem_30m_wgs84.tif` | 成都样例，EPSG:4326，1800×1800 像元 |
| `sample/dem_30m_utm.tif` | 同范围，UTM 48N（EPSG:32648），单位米 |
| `sample/dem_hillshade.png` | 晕渲图 |
| `sample/cover.png` | 分层设色成图 |
| `使用说明.md` | 三步上手、参数、UTM 带号换算、常见报错 |

## 使用

```bash
pip install rasterio numpy matplotlib
python fetch_dem.py --bbox 103.60 30.90 104.10 31.40 --out out --utm 48 --hillshade
python make_cover.py out/dem_30m_wgs84.tif out/cover.png
```

`--bbox` 顺序：经度最小 纬度最小 经度最大 纬度最大（WGS84 十进制度）。
既有的城市范围可用 `--city chengdu|mianyang|beijing|shanghai`。
网络需要时设 `$env:HTTPS_PROXY="http://127.0.0.1:7897"`；`PROJ_LIB` 被别的 GIS 软件占用时指向 `QGIS/share/proj`。

## 样例范围

103.60–104.10°E，30.90–31.40°N（成都平原西缘—龙门山），约 48 × 55 km，1 弧秒网格，高程 502–4495 m。

## 数据来源与许可

- 数据源：**Copernicus DEM GLO-30**（ESA / 欧盟 Copernicus 计划）
- 许可：开放许可，可商用、可再分发，署名 `© DLR e.V. 2010-2014 / ESA, Copernicus DEM`
- 分辨率为 1 弧秒（约 30 m），属 DSM（含地表覆盖物），垂直精度平地约 ±2 m
- 不含任何测绘涉密数据；成图仅作示意，非标准地图，不含审图号

替代免费源：SRTM 30 m（NASA）、ASTER GDEM 30 m（NASA/METI）、ALOS World 3D 30 m（JAXA）。

## 使用场景

GIS 作业、毕业论文制图、项目底图；坡度坡向与等高线、汇水分析；批量取研究区高程。

