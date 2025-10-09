#!/bin/bash

echo "============================================================"
echo "🎯 手势识别布告栏系统"
echo "    自适应启动 - 支持4K电视、大屏显示、标准设备"
echo "============================================================"
echo

echo "🔍 检查Python环境..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3未安装或未添加到PATH"
    echo "请先安装Python 3.8或更高版本"
    exit 1
fi
echo "✅ Python环境正常"
echo

echo "🔍 检查依赖包..."
python3 -c "import cv2, numpy, PIL, mediapipe, flask" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "❌ 缺少必要的依赖包"
    echo "正在安装依赖包..."
    pip3 install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "❌ 依赖包安装失败"
        echo "请手动运行: pip3 install -r requirements.txt"
        exit 1
    fi
fi
echo "✅ 依赖包检查完成"
echo

echo "🚀 启动手势识别布告栏系统..."
echo
echo "📋 系统特性:"
echo "   ✅ 自适应启动 - 自动检测设备能力"
echo "   ✅ 4K电视支持 - 自动优化4K显示"
echo "   ✅ 大屏显示 - 支持各种屏幕尺寸"
echo "   ✅ 手势识别 - 支持点赞和OK手势"
echo "   ✅ Web管理 - 内置Web管理后台"
echo "   ✅ 全屏显示 - 支持全屏和窗口模式切换"
echo
echo "📋 操作说明:"
echo "   - 程序启动时自动全屏（无顶部栏）"
echo "   - 按 ESC 键退出全屏，变成小窗口（有顶部栏）"
echo "   - 按 F 键重新全屏"
echo "   - 按 Q 键退出程序"
echo "   - Web管理后台: http://localhost:5000"
echo

python3 main.py

if [ $? -ne 0 ]; then
    echo
    echo "❌ 系统运行异常"
    echo "请检查日志文件获取详细信息"
    echo "日志文件位置: logs/gesture_system_*.log"
    read -p "按回车键退出..."
fi

echo
echo "🏁 系统已退出"
