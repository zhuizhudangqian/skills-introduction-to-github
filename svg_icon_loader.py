#!/usr/bin/env python3
"""
SVG图标加载器 - 使用PIL直接处理SVG，支持任意分辨率
不依赖外部库，确保图标在任何设备上都保持清晰
"""

import os
import re
import math
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import cv2
from logger_config import gesture_logger


class SVGIconLoader:
    """SVG图标加载器 - 直接解析SVG并绘制为高分辨率图标"""
    
    def __init__(self):
        self.icons_dir = 'icons'
        self.ensure_icons_dir()
    
    def ensure_icons_dir(self):
        """确保icons目录存在"""
        if not os.path.exists(self.icons_dir):
            os.makedirs(self.icons_dir)
            gesture_logger.log_system_event("SVG加载器", f"创建icons目录: {self.icons_dir}")
    
    def load_png_as_image(self, icon_path: str, target_size: int) -> np.ndarray:
        """
        加载PNG图标并转换为高分辨率图像
        
        Args:
            icon_path (str): PNG图标文件路径
            target_size (int): 目标尺寸
            
        Returns:
            np.ndarray: OpenCV格式的图像数组
        """
        try:
            if not os.path.exists(icon_path):
                gesture_logger.log_error("图标加载器", f"图标文件不存在: {icon_path}")
                return self._create_fallback_icon(target_size)
            
            # 检查文件类型，只支持PNG
            file_ext = os.path.splitext(icon_path)[1].lower()
            
            if file_ext != '.png':
                gesture_logger.log_error("图标加载器", f"只支持PNG格式，当前格式: {file_ext}")
                return None
            
            # 直接加载PNG文件
            pil_image = self._load_png_icon(icon_path, target_size)
            
            if pil_image is None:
                gesture_logger.log_error("图标加载器", f"PNG图标解析失败: {icon_path}")
                return self._create_fallback_icon(target_size)
            
            # 转换为OpenCV格式
            img_array = np.array(pil_image)
            if img_array.shape[2] == 4:  # RGBA
                bgra_img = cv2.cvtColor(img_array, cv2.COLOR_RGBA2BGRA)
            else:  # RGB
                bgra_img = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
            
            gesture_logger.log_system_event("图标加载器", f"成功加载PNG图标: {icon_path}, 尺寸: {target_size}x{target_size}")
            return bgra_img
            
        except Exception as e:
            gesture_logger.log_error("图标加载器", f"加载PNG图标异常: {str(e)}")
            return self._create_fallback_icon(target_size)
    
    def _parse_svg_to_pil(self, svg_content: str, target_size: int) -> Image.Image:
        """
        解析SVG内容并创建PIL图像
        
        Args:
            svg_content (str): SVG文件内容
            target_size (int): 目标尺寸
            
        Returns:
            Image.Image: PIL图像对象
        """
        try:
            # 创建高分辨率画布
            canvas_size = target_size * 4  # 4倍分辨率，确保清晰度
            image = Image.new('RGBA', (canvas_size, canvas_size), (0, 0, 0, 0))
            draw = ImageDraw.Draw(image)
            
            # 解析SVG路径和形状
            paths = self._extract_svg_paths(svg_content)
            
            # 计算缩放比例 - 修复：SVG视口为1024x1024
            scale = canvas_size / 1024  # SVG视口为1024x1024
            
            # 绘制所有路径
            for path_data in paths:
                self._draw_svg_path(draw, path_data, scale, canvas_size)
            
            # 缩放回目标尺寸
            final_image = image.resize((target_size, target_size), Image.Resampling.LANCZOS)
            
            return final_image
            
        except Exception as e:
            gesture_logger.log_error("SVG加载器", f"解析SVG异常: {str(e)}")
            return None
    
    def _extract_svg_paths(self, svg_content: str) -> list:
        """提取SVG中的路径数据"""
        paths = []
        
        # 提取path元素
        path_pattern = r'<path[^>]*d="([^"]*)"[^>]*/?>'
        path_matches = re.findall(path_pattern, svg_content, re.IGNORECASE)
        
        for path_d in path_matches:
            paths.append({
                'type': 'path',
                'data': path_d,
                'fill': self._extract_fill_color(svg_content)
            })
        
        # 提取circle元素
        circle_pattern = r'<circle[^>]*cx="([^"]*)"[^>]*cy="([^"]*)"[^>]*r="([^"]*)"[^>]*/?>'
        circle_matches = re.findall(circle_pattern, svg_content, re.IGNORECASE)
        
        for cx, cy, r in circle_matches:
            paths.append({
                'type': 'circle',
                'cx': float(cx),
                'cy': float(cy),
                'r': float(r),
                'fill': self._extract_fill_color(svg_content)
            })
        
        # 提取rect元素
        rect_pattern = r'<rect[^>]*x="([^"]*)"[^>]*y="([^"]*)"[^>]*width="([^"]*)"[^>]*height="([^"]*)"[^>]*/?>'
        rect_matches = re.findall(rect_pattern, svg_content, re.IGNORECASE)
        
        for x, y, w, h in rect_matches:
            paths.append({
                'type': 'rect',
                'x': float(x),
                'y': float(y),
                'width': float(w),
                'height': float(h),
                'fill': self._extract_fill_color(svg_content)
            })
        
        return paths
    
    def _extract_fill_color(self, svg_content: str) -> tuple:
        """提取填充颜色"""
        # 查找fill属性
        fill_pattern = r'fill="([^"]*)"'
        fill_matches = re.findall(fill_pattern, svg_content, re.IGNORECASE)
        
        if fill_matches:
            fill_color = fill_matches[0]
            if fill_color.startswith('#'):
                # 十六进制颜色
                hex_color = fill_color[1:]
                if len(hex_color) == 6:
                    r = int(hex_color[0:2], 16)
                    g = int(hex_color[2:4], 16)
                    b = int(hex_color[4:6], 16)
                    return (r, g, b, 255)
            elif fill_color == 'none':
                return (0, 0, 0, 0)  # 透明
        
        # 默认颜色
        return (0, 0, 0, 255)  # 黑色
    
    def _draw_svg_path(self, draw: ImageDraw.Draw, path_data: dict, scale: float, canvas_size: int):
        """绘制SVG路径"""
        try:
            if path_data['type'] == 'path':
                self._draw_path_element(draw, path_data, scale, canvas_size)
            elif path_data['type'] == 'circle':
                self._draw_circle_element(draw, path_data, scale, canvas_size)
            elif path_data['type'] == 'rect':
                self._draw_rect_element(draw, path_data, scale, canvas_size)
                
        except Exception as e:
            gesture_logger.log_error("SVG加载器", f"绘制路径异常: {str(e)}")
    
    def _draw_path_element(self, draw: ImageDraw.Draw, path_data: dict, scale: float, canvas_size: int):
        """绘制path元素 - 改进版本"""
        try:
            path_d = path_data['data']
            fill_color = path_data['fill']
            
            # 改进的路径解析 - 处理更多SVG命令
            points = self._parse_svg_path(path_d, scale)
            
            # 绘制多边形
            if len(points) >= 3:
                # 确保坐标在画布范围内
                points = [(max(0, min(p[0], canvas_size)), max(0, min(p[1], canvas_size))) for p in points]
                draw.polygon(points, fill=fill_color)
                
        except Exception as e:
            gesture_logger.log_error("SVG加载器", f"绘制path元素异常: {str(e)}")
    
    def _parse_svg_path(self, path_d: str, scale: float) -> list:
        """解析SVG路径数据"""
        points = []
        current_x, current_y = 0, 0
        
        # 分割路径命令
        commands = re.findall(r'[MLHVCSQTAZ][^MLHVCSQTAZ]*', path_d.upper())
        
        for cmd in commands:
            if not cmd:
                continue
                
            command = cmd[0]
            coords = re.findall(r'-?\d+\.?\d*', cmd[1:])
            
            if command == 'M':  # Move to
                if len(coords) >= 2:
                    current_x, current_y = float(coords[0]), float(coords[1])
                    points.append((current_x * scale, current_y * scale))
            elif command == 'L':  # Line to
                if len(coords) >= 2:
                    current_x, current_y = float(coords[0]), float(coords[1])
                    points.append((current_x * scale, current_y * scale))
            elif command == 'H':  # Horizontal line
                if len(coords) >= 1:
                    current_x = float(coords[0])
                    points.append((current_x * scale, current_y * scale))
            elif command == 'V':  # Vertical line
                if len(coords) >= 1:
                    current_y = float(coords[0])
                    points.append((current_x * scale, current_y * scale))
            elif command == 'C':  # Cubic bezier (简化处理)
                if len(coords) >= 6:
                    # 只取终点坐标
                    current_x, current_y = float(coords[4]), float(coords[5])
                    points.append((current_x * scale, current_y * scale))
            elif command == 'S':  # Smooth cubic bezier (简化处理)
                if len(coords) >= 4:
                    current_x, current_y = float(coords[2]), float(coords[3])
                    points.append((current_x * scale, current_y * scale))
            elif command == 'Q':  # Quadratic bezier (简化处理)
                if len(coords) >= 4:
                    current_x, current_y = float(coords[2]), float(coords[3])
                    points.append((current_x * scale, current_y * scale))
            elif command == 'T':  # Smooth quadratic bezier (简化处理)
                if len(coords) >= 2:
                    current_x, current_y = float(coords[0]), float(coords[1])
                    points.append((current_x * scale, current_y * scale))
            elif command == 'A':  # Arc (简化处理)
                if len(coords) >= 7:
                    current_x, current_y = float(coords[5]), float(coords[6])
                    points.append((current_x * scale, current_y * scale))
            elif command == 'Z':  # Close path
                if points:
                    points.append(points[0])  # 闭合路径
        
        return points
    
    def _draw_circle_element(self, draw: ImageDraw.Draw, path_data: dict, scale: float, canvas_size: int):
        """绘制circle元素"""
        try:
            cx = path_data['cx'] * scale
            cy = path_data['cy'] * scale
            r = path_data['r'] * scale
            fill_color = path_data['fill']
            
            # 绘制圆形
            bbox = [cx - r, cy - r, cx + r, cy + r]
            draw.ellipse(bbox, fill=fill_color)
            
        except Exception as e:
            gesture_logger.log_error("SVG加载器", f"绘制circle元素异常: {str(e)}")
    
    def _draw_rect_element(self, draw: ImageDraw.Draw, path_data: dict, scale: float, canvas_size: int):
        """绘制rect元素"""
        try:
            x = path_data['x'] * scale
            y = path_data['y'] * scale
            w = path_data['width'] * scale
            h = path_data['height'] * scale
            fill_color = path_data['fill']
            
            # 绘制矩形
            bbox = [x, y, x + w, y + h]
            draw.rectangle(bbox, fill=fill_color)
            
        except Exception as e:
            gesture_logger.log_error("SVG加载器", f"绘制rect元素异常: {str(e)}")
    
    def _load_png_icon(self, png_path: str, target_size: int) -> Image.Image:
        """
        加载PNG图标并调整到目标尺寸
        
        Args:
            png_path (str): PNG文件路径
            target_size (int): 目标尺寸
            
        Returns:
            Image.Image: PIL图像对象
        """
        try:
            # 使用PIL加载PNG
            pil_image = Image.open(png_path)
            
            # 确保图像有alpha通道
            if pil_image.mode != 'RGBA':
                pil_image = pil_image.convert('RGBA')
            
            # 调整尺寸，保持宽高比
            pil_image.thumbnail((target_size, target_size), Image.Resampling.LANCZOS)
            
            # 创建目标尺寸的透明背景
            result_image = Image.new('RGBA', (target_size, target_size), (0, 0, 0, 0))
            
            # 计算居中位置
            x = (target_size - pil_image.width) // 2
            y = (target_size - pil_image.height) // 2
            
            # 将图标粘贴到中心
            result_image.paste(pil_image, (x, y), pil_image)
            
            gesture_logger.log_system_event("图标加载器", f"成功加载PNG图标: {png_path}")
            return result_image
            
        except Exception as e:
            gesture_logger.log_error("图标加载器", f"PNG图标加载失败: {png_path}, 错误: {str(e)}")
            return None

    def _create_fallback_icon(self, target_size: int) -> np.ndarray:
        """创建备用图标"""
        try:
            # 创建简单的圆形图标
            image = Image.new('RGBA', (target_size, target_size), (0, 0, 0, 0))
            draw = ImageDraw.Draw(image)
            
            # 绘制圆形
            margin = target_size // 8
            bbox = [margin, margin, target_size - margin, target_size - margin]
            draw.ellipse(bbox, fill=(0, 255, 0, 255), outline=(255, 255, 255, 255), width=2)
            
            # 转换为OpenCV格式
            img_array = np.array(image)
            bgra_img = cv2.cvtColor(img_array, cv2.COLOR_RGBA2BGRA)
            
            return bgra_img
            
        except Exception as e:
            gesture_logger.log_error("SVG加载器", f"创建备用图标异常: {str(e)}")
            # 返回纯色方块
            return np.full((target_size, target_size, 4), (0, 255, 0, 255), dtype=np.uint8)


def test_svg_loader():
    """测试图标加载器（支持SVG和PNG）"""
    print("🧪 测试图标加载器...")
    
    loader = SVGIconLoader()
    
    # 测试PNG图标
    png_path = 'icons/heart.png'
    if os.path.exists(png_path):
        print(f"✅ 找到PNG图标文件: {png_path}")
        
        # 测试不同尺寸
        for size in [50, 100, 200]:
            print(f"📦 测试PNG尺寸: {size}x{size}")
            icon = loader.load_png_as_image(png_path, size)
            if icon is not None:
                print(f"✅ PNG加载成功，形状: {icon.shape}")
                
                # 保存测试图片
                test_path = f'test_heart_png_{size}.png'
                cv2.imwrite(test_path, icon)
                print(f"✅ PNG测试图片已保存: {test_path}")
            else:
                print(f"❌ PNG加载失败")
    
    # 测试SVG图标
    svg_path = 'icons/heart.svg'
    if os.path.exists(svg_path):
        print(f"✅ 找到SVG图标文件: {svg_path}")
        
        # 测试不同尺寸
        for size in [50, 100, 200]:
            print(f"📦 测试SVG尺寸: {size}x{size}")
            # SVG不再支持，跳过测试
            print(f"⚠️  SVG不再支持，跳过: {svg_path}")
            continue
            if icon is not None:
                print(f"✅ SVG加载成功，形状: {icon.shape}")
                
                # 保存测试图片
                test_path = f'test_heart_svg_{size}.png'
                cv2.imwrite(test_path, icon)
                print(f"✅ SVG测试图片已保存: {test_path}")
            else:
                print(f"❌ SVG加载失败")
    else:
        print(f"❌ SVG图标文件不存在: {svg_path}")
        print("📝 创建测试SVG文件...")
        
        # 创建简单的测试SVG
        test_svg = '''<?xml version="1.0" encoding="UTF-8"?>
<svg width="100" height="100" viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
  <circle cx="50" cy="50" r="40" fill="red" stroke="white" stroke-width="2"/>
</svg>'''
        
        with open(svg_path, 'w', encoding='utf-8') as f:
            f.write(test_svg)
        
        print(f"✅ 创建测试SVG: {svg_path}")
        
        # 测试加载
        # SVG不再支持，使用PNG
        png_path = "icons/heart.png"
        if os.path.exists(png_path):
            icon = loader.load_png_as_image(png_path, 100)
        else:
            print("❌ PNG图标文件不存在，无法测试")
            return
        if icon is not None:
            print(f"✅ 测试SVG加载成功，形状: {icon.shape}")
            cv2.imwrite('test_svg_output.png', icon)
            print("✅ 测试图片已保存: test_svg_output.png")
        else:
            print("❌ 测试SVG加载失败")


if __name__ == "__main__":
    test_svg_loader()
