@echo off
echo 安装SVG支持依赖...
echo.

echo 安装cairosvg库...
pip install cairosvg>=2.7.0,<3.0.0

echo.
echo SVG支持安装完成！
echo 现在系统支持SVG格式的图标，可以无损缩放到任意大小。
echo.
pause
