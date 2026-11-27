@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ================================================
echo  DEM 30m 样例一键生成（成都平原-龙门山）
echo ================================================
echo.

python -c "import rasterio" 2>nul
if errorlevel 1 (
  echo 首次运行，正在安装依赖 rasterio / numpy / matplotlib ...
  python -m pip install -r requirements.txt
  echo.
)

echo [1/2] 下载并裁剪 DEM ...
python fetch_dem.py --bbox 103.60 30.90 104.10 31.40 --out sample --utm 48 --hillshade
if errorlevel 1 goto fail

echo.
echo [2/2] 生成分层设色成图 ...
python make_cover.py sample/dem_30m_wgs84.tif sample/cover.png
if errorlevel 1 goto fail

echo.
echo 完成！结果在 sample 目录：
echo   dem_30m_wgs84.tif  经纬度版
echo   dem_30m_utm.tif    UTM 48N 版
echo   dem_hillshade.png  晕渲图
echo   cover.png          成图
echo.
pause
exit /b 0

:fail
echo.
echo 出错了，把上面的报错发给我（把 使用说明.md 第 4 节也看一眼）。
pause
exit /b 1
