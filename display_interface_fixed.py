"""
界面显示模块 - 修复版本
使用主线程显示模式，避免OpenCV阻塞问题
支持手势图标显示和内容展示
"""

import cv2
import numpy as np
import threading
import time
import os
import queue
import tkinter as tk
from typing import Optional, Tuple, Dict, Any, List
from PIL import Image, ImageDraw, ImageFont
import io
# import cairosvg  # 移除cairosvg依赖
from logger_config import gesture_logger
from svg_icon_loader import SVGIconLoader
from unified_image_processor import UnifiedImageProcessor
from performance_monitor import performance_monitor


class DisplayInterface:
    """显示界面类 - 使用主线程显示模式避免阻塞"""
    
    def __init__(self, screen_width: int = None, screen_height: int = None):
        """
        初始化显示界面 - 支持自适应分辨率
        
        Args:
            screen_width (int): 屏幕宽度，None时自动检测
            screen_height (int): 屏幕高度，None时自动检测
        """
        # 自动检测屏幕分辨率
        if screen_width is None or screen_height is None:
            self.screen_width, self.screen_height = self._detect_screen_resolution()
        else:
            self.screen_width = screen_width
            self.screen_height = screen_height
        
        # 检测设备类型并调整参数
        self.device_type = self._detect_device_type()
        self._adjust_parameters_for_device()
        
        self.is_running = False
        self.update_lock = threading.Lock()
        self.window_closed = False  # 窗口关闭标志
        
        # 使用队列进行线程间通信
        self.frame_queue = queue.Queue(maxsize=2)
        self.command_queue = queue.Queue()
        
        # 手势图标状态 - 支持漂浮动画（自适应大小）
        self.gesture_icon_states = {
            'thumbs_up': {
                'visible': False,
                'start_time': 0,
                'duration': self.icon_duration,  # 自适应漂浮时间
                'start_y': 0,     # 起始Y位置
                'current_y': 0,   # 当前Y位置
                'icon_size': self.icon_size,  # 自适应图标大小
                'color': (0, 255, 0),  # 绿色
                'text': '👍'
            },
            'ok': {
                'visible': False,
                'start_time': 0,
                'duration': self.icon_duration,  # 自适应漂浮时间
                'start_y': 0,     # 起始Y位置
                'current_y': 0,   # 当前Y位置
                'icon_size': self.icon_size,  # 自适应图标大小
                'color': (0, 255, 255),  # 黄色
                'text': 'OK'
            }
        }
        
        # 动画队列 - 支持多个动画同时进行
        self.animation_queue = []
        self.max_concurrent_animations = 100  # 增加最大同时动画数量，支持更多并发动画
        
        # 内容显示
        self.current_content = None
        self.content_type = None  # 'image', 'text', 'video'
        
        # 背景设置
        self.background_color = (0, 0, 0)  # 纯黑色背景
        
        # 显示控制
        self.display_enabled = False
        self.last_frame_time = 0
        self.frame_interval = 0.033  # 30FPS
        
        # SVG图标加载器
        self.svg_loader = SVGIconLoader()
        
        # 图片处理器（性能优化）
        self.image_processor = UnifiedImageProcessor(max_cache_size=20, max_memory_mb=500)
        
        # 兼容性：保留旧的缓存系统
        self.image_cache = {}
        self.cache_max_size = 10  # 最大缓存图片数量
        self.cache_max_memory = 500 * 1024 * 1024  # 最大缓存内存500MB
        
        # 内存监控
        self.memory_usage = 0
        self.last_memory_check = 0
        self.memory_check_interval = 30  # 30秒检查一次内存
        
        gesture_logger.log_system_event("显示界面", "初始化完成")
    
    def start_display(self):
        """开始显示 - 非阻塞模式"""
        try:
            self.is_running = True
            self.display_enabled = True
            self.window_closed = False  # 重置窗口关闭标志
            
            # 创建窗口 - 使用全屏模式
            cv2.namedWindow('Gesture Display System', cv2.WINDOW_NORMAL)
            
            # 设置窗口关闭回调
            cv2.setMouseCallback('Gesture Display System', self._on_mouse_event)
            
            # 设置全屏显示，隐藏窗口顶部条
            cv2.setWindowProperty('Gesture Display System', cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
            
            # 设置窗口属性，避免阻塞
            cv2.setWindowProperty('Gesture Display System', cv2.WND_PROP_TOPMOST, 0)
            
            # 隐藏鼠标光标
            self._hide_mouse_cursor()
            
            gesture_logger.log_system_event("显示界面", "开始显示 - 全屏模式，鼠标已隐藏")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"启动显示失败: {str(e)}")
            raise
    
    def _on_mouse_event(self, event, x, y, flags, param):
        """鼠标事件处理 - 用于检测窗口关闭"""
        # 这个函数主要用于设置鼠标回调，实际的窗口关闭检测在update_display中
        pass
    
    def stop_display(self):
        """停止显示"""
        try:
            self.is_running = False
            self.display_enabled = False
            
            # 显示鼠标光标
            self._show_mouse_cursor()
            
            # 清理队列
            while not self.frame_queue.empty():
                try:
                    self.frame_queue.get_nowait()
                except queue.Empty:
                    break
            
            cv2.destroyAllWindows()
            
            gesture_logger.log_system_event("显示界面", "停止显示，鼠标已恢复")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"停止显示异常: {str(e)}")
    
    def update_display(self):
        """更新显示 - 必须在主线程中调用（性能优化版本）"""
        if not self.display_enabled:
            gesture_logger.log_system_event("显示界面", "显示未启用，跳过更新")
            return True
        
        # 检查窗口是否被关闭
        try:
            if cv2.getWindowProperty('Gesture Display System', cv2.WND_PROP_VISIBLE) < 1:
                gesture_logger.log_system_event("显示界面", "检测到窗口被关闭")
                self.window_closed = True
                self.stop_display()
                return False
        except:
            # 如果窗口不存在，也认为被关闭了
            gesture_logger.log_system_event("显示界面", "窗口不存在，认为被关闭")
            self.window_closed = True
            self.stop_display()
            return False
            
        try:
            current_time = time.time()
            
            # 控制帧率
            if current_time - self.last_frame_time < self.frame_interval:
                return True
                
            self.last_frame_time = current_time
            
            # 记录帧时间（性能监控）
            performance_monitor.record_frame()
            
            # 创建显示帧
            gesture_logger.log_system_event("显示界面", "开始创建显示帧")
            frame = self._create_display_frame()
            gesture_logger.log_system_event("显示界面", "显示帧创建完成")
            
            # 显示图像
            gesture_logger.log_system_event("显示界面", "开始显示图像")
            cv2.imshow('Gesture Display System', frame)
            gesture_logger.log_system_event("显示界面", "图像显示完成")
            
            # 非阻塞按键检查
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):  # 'q' 键退出程序
                gesture_logger.log_system_event("显示界面", "用户请求退出程序")
                self.stop_display()
                return False
            elif key == 27:  # ESC 键退出全屏模式
                gesture_logger.log_system_event("显示界面", "用户请求退出全屏模式")
                self._exit_fullscreen()
            elif key == ord('f'):  # 'f' 键重新全屏
                gesture_logger.log_system_event("显示界面", "用户请求全屏模式")
                self._enter_fullscreen()
                
            gesture_logger.log_system_event("显示界面", "显示更新完成")
            return True
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"更新显示异常: {str(e)}")
            return False
    
    def _create_display_frame(self) -> np.ndarray:
        """创建显示帧"""
        try:
            gesture_logger.log_system_event("显示界面", "开始创建显示帧")
            
            # 如果有图片内容，直接显示图片
            if self.current_content and self.content_type == 'image':
                gesture_logger.log_system_event("显示界面", "显示图片内容")
                frame = self._display_image_content_only()
            else:
                # 没有图片时，显示默认背景
                gesture_logger.log_system_event("显示界面", "显示默认背景")
                frame = self._create_default_background()
            
            # 在图片上添加手势图标（如果有手势）
            gesture_logger.log_system_event("显示界面", "检查手势图标")
            frame = self._add_gesture_icons(frame)
            gesture_logger.log_system_event("显示界面", "手势图标处理完成")
            
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"创建显示帧异常: {str(e)}")
            return self._create_default_background()
    
    def _create_default_background(self) -> np.ndarray:
        """创建默认背景"""
        try:
            # 创建纯黑色背景
            background = np.full((self.screen_height, self.screen_width, 3), self.background_color, dtype=np.uint8)
            
            # 添加标题
            cv2.putText(background, 'Gesture Display System', 
                       (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 3)
            
            # 添加按键说明
            cv2.putText(background, 'Press Q to exit program', 
                       (50, 150), cv2.FONT_HERSHEY_SIMPLEX, 1, (200, 200, 200), 2)
            cv2.putText(background, 'Press ESC to exit fullscreen', 
                       (50, 180), cv2.FONT_HERSHEY_SIMPLEX, 1, (200, 200, 200), 2)
            cv2.putText(background, 'Press F to enter fullscreen', 
                       (50, 210), cv2.FONT_HERSHEY_SIMPLEX, 1, (200, 200, 200), 2)
            
            return background
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"创建默认背景异常: {str(e)}")
            return np.zeros((self.screen_height, self.screen_width, 3), dtype=np.uint8)
    
    def _add_gesture_icons(self, frame: np.ndarray) -> np.ndarray:
        """添加手势图标（使用动画队列）"""
        try:
            current_time = time.time()
            
            with self.update_lock:
                # 清理已完成的动画
                self.animation_queue = [
                    anim for anim in self.animation_queue 
                    if current_time - anim['start_time'] < anim['duration'] + 1.0  # 额外1秒缓冲
                ]
                
                # 绘制所有活跃的动画
                for animation in self.animation_queue:
                    if animation['visible']:
                        frame = self._draw_animation_icon(frame, animation)
            
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"添加手势图标异常: {str(e)}")
            return frame
    
    def _draw_animation_icon(self, frame: np.ndarray, animation: dict) -> np.ndarray:
        """绘制动画图标 - 支持基于位置的漂浮动画效果"""
        try:
            current_time = time.time()
            elapsed_time = current_time - animation['start_time']
            
            # 计算动画进度
            progress = min(elapsed_time / animation['duration'], 1.0)
            
            # 使用缓动函数让动画更自然
            import math
            ease_out = 1 - math.pow(1 - progress, 3)
            
            # 计算当前位置
            start_x = animation['start_x']
            start_y = animation['start_y']
            end_x = start_x  # 水平位置保持不变
            # 修改漂浮距离：让图标完全漂浮出屏幕顶部
            end_y = -self.icon_size - 50  # 漂浮到屏幕顶部上方
            
            current_x = int(start_x + (end_x - start_x) * ease_out)
            current_y = int(start_y + (end_y - start_y) * ease_out)
            
            # 如果图标已经漂浮出屏幕，标记为不可见
            if current_y < -self.icon_size - 20:
                animation['visible'] = False
                return frame
            
            # 获取图标属性
            icon_size = animation['icon_size']
            
            # 加载对应的图标图片
            icon_path = self._get_icon_path(animation['gesture_type'])
            if icon_path and os.path.exists(icon_path):
                # 加载图标图片（支持SVG和PNG）
                target_size = icon_size * 2
                icon_img = self._load_icon_image(icon_path, target_size)
                if icon_img is not None:
                    
                    # 计算图标在帧中的位置
                    x1 = current_x - target_size // 2
                    y1 = current_y - target_size // 2
                    x2 = x1 + target_size
                    y2 = y1 + target_size
                    
                    # 计算实际绘制区域（允许图标超出屏幕边界）
                    # 只限制左右边界，允许上下超出屏幕
                    draw_x1 = max(0, x1)
                    draw_y1 = y1  # 允许Y坐标超出屏幕边界
                    draw_x2 = min(frame.shape[1], x2)
                    draw_y2 = y2  # 允许Y坐标超出屏幕边界
                    
                    # 计算图标中对应的区域
                    icon_x1 = draw_x1 - x1
                    icon_y1 = draw_y1 - y1
                    icon_x2 = icon_x1 + (draw_x2 - draw_x1)
                    icon_y2 = icon_y1 + (draw_y2 - draw_y1)
                    
                    # 确保有有效的绘制区域（只检查X坐标，Y坐标允许超出屏幕）
                    if draw_x2 > draw_x1 and icon_x2 > icon_x1:
                        # 进一步限制绘制区域到屏幕范围内
                        screen_draw_x1 = max(0, draw_x1)
                        screen_draw_y1 = max(0, draw_y1)
                        screen_draw_x2 = min(frame.shape[1], draw_x2)
                        screen_draw_y2 = min(frame.shape[0], draw_y2)
                        
                        # 如果图标完全超出屏幕，跳过绘制
                        if screen_draw_x2 <= screen_draw_x1 or screen_draw_y2 <= screen_draw_y1:
                            return frame
                        # 计算图标中对应的区域（基于屏幕绘制区域）
                        screen_icon_x1 = screen_draw_x1 - x1
                        screen_icon_y1 = screen_draw_y1 - y1
                        screen_icon_x2 = screen_icon_x1 + (screen_draw_x2 - screen_draw_x1)
                        screen_icon_y2 = screen_icon_y1 + (screen_draw_y2 - screen_draw_y1)
                        
                        # 如果有透明通道，进行alpha混合
                        if icon_img.shape[2] == 4:  # 有alpha通道
                            alpha = icon_img[screen_icon_y1:screen_icon_y2, screen_icon_x1:screen_icon_x2, 3] / 255.0
                            for c in range(3):
                                frame[screen_draw_y1:screen_draw_y2, screen_draw_x1:screen_draw_x2, c] = (alpha * icon_img[screen_icon_y1:screen_icon_y2, screen_icon_x1:screen_icon_x2, c] + 
                                                                             (1 - alpha) * frame[screen_draw_y1:screen_draw_y2, screen_draw_x1:screen_draw_x2, c])
                        else:  # 没有透明通道，直接覆盖
                            frame[screen_draw_y1:screen_draw_y2, screen_draw_x1:screen_draw_x2] = icon_img[screen_icon_y1:screen_icon_y2, screen_icon_x1:screen_icon_x2, :3]
                        
                        gesture_logger.log_system_event("显示界面", f"在位置 ({current_x}, {current_y}) 绘制{animation['gesture_type']}图标")
                        return frame
            
            # 如果图标文件不存在，使用备用方案（简单圆形）
            color = animation['color']
            text = animation['text']
            
            # 绘制圆形背景
            cv2.circle(frame, (current_x, current_y), icon_size, color, -1)
            cv2.circle(frame, (current_x, current_y), icon_size, (255, 255, 255), 3)
            
            # 绘制文字/符号
            if animation['gesture_type'] == 'thumbs_up':
                cv2.putText(frame, text, (current_x - 15, current_y + 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
            else:  # ok
                cv2.putText(frame, text, (current_x - 20, current_y + 5), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            
            gesture_logger.log_system_event("显示界面", f"在位置 ({current_x}, {current_y}) 绘制{animation['gesture_type']}图标（备用方案）")
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"绘制手势图标异常: {str(e)}")
            return frame
    
    def _get_icon_path(self, gesture_type: str) -> str:
        """获取手势图标文件路径"""
        icon_mapping = {
            'ok': 'icons/ok_gesture.png',
            'thumbs_up': 'icons/heart.png'  # 使用心形图标表示点赞
        }
        return icon_mapping.get(gesture_type, '')
    
    def _load_icon_image(self, icon_path: str, target_size: int) -> Optional[np.ndarray]:
        """加载图标图片（只支持PNG格式）"""
        try:
            if icon_path.lower().endswith('.png'):
                # 使用PNG加载器处理PNG格式
                return self.svg_loader.load_png_as_image(icon_path, target_size)
            else:
                # 只支持PNG格式
                gesture_logger.log_error("显示接口", f"只支持PNG格式，当前文件: {icon_path}")
                return None
        except Exception as e:
            gesture_logger.log_error("显示界面", f"加载图标图片异常: {str(e)}")
            return None
    
    
    def _add_content(self, frame: np.ndarray) -> np.ndarray:
        """添加内容"""
        try:
            gesture_logger.log_system_event("显示界面", f"添加内容 - 类型: {self.content_type}, 内容: {self.current_content}")
            
            if self.content_type == 'image' and self.current_content:
                # 显示图片内容
                gesture_logger.log_system_event("显示界面", "开始显示图片内容")
                frame = self._display_image_content(frame)
            elif self.content_type == 'text' and self.current_content:
                # 显示文本内容
                gesture_logger.log_system_event("显示界面", "开始显示文本内容")
                frame = self._display_text_content(frame)
            else:
                gesture_logger.log_system_event("显示界面", f"内容类型不匹配或内容为空 - 类型: {self.content_type}, 内容: {self.current_content}")
            
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"添加内容异常: {str(e)}")
            return frame
    
    def _add_default_content(self, frame: np.ndarray) -> np.ndarray:
        """添加默认内容"""
        try:
            # 显示欢迎信息
            welcome_text = "Gesture Display System"
            cv2.putText(frame, welcome_text, 
                       (self.screen_width // 2 - 200, self.screen_height // 2 - 50), 
                       cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 3)
            
            # 显示使用说明
            instruction_text = "Make a gesture to interact"
            cv2.putText(frame, instruction_text, 
                       (self.screen_width // 2 - 150, self.screen_height // 2 + 50), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (200, 200, 200), 2)
            
            # 显示手势说明
            gesture_text = "Thumbs Up: Show Images | OK: Show Info"
            cv2.putText(frame, gesture_text, 
                       (self.screen_width // 2 - 200, self.screen_height // 2 + 100), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (150, 150, 150), 2)
            
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"添加默认内容异常: {str(e)}")
            return frame
    
    def _display_image_content_only(self) -> np.ndarray:
        """只显示图片内容，不添加其他信息"""
        try:
            gesture_logger.log_system_event("显示界面", f"只显示图片 - 内容: {self.current_content}")
            
            # 如果当前内容是文件夹路径，显示最新图片
            if isinstance(self.current_content, str) and os.path.isdir(self.current_content):
                gesture_logger.log_system_event("显示界面", f"检测到文件夹路径: {self.current_content}")
                return self._display_folder_image_only(self.current_content)
            # 如果当前内容是单个图片路径
            elif isinstance(self.current_content, str) and os.path.exists(self.current_content):
                gesture_logger.log_system_event("显示界面", f"检测到图片文件路径: {self.current_content}")
                return self._display_single_image_only(self.current_content)
            else:
                gesture_logger.log_system_event("显示界面", f"内容不是有效的路径: {self.current_content}")
                return self._create_default_background()
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"只显示图片异常: {str(e)}")
            return self._create_default_background()

    def _display_image_content(self, frame: np.ndarray) -> np.ndarray:
        """显示图片内容 - 支持文件夹图片轮播"""
        try:
            gesture_logger.log_system_event("显示界面", f"当前内容类型: {type(self.current_content)}, 内容: {self.current_content}")
            
            # 如果当前内容是文件夹路径，则轮播显示文件夹中的图片
            if isinstance(self.current_content, str) and os.path.isdir(self.current_content):
                gesture_logger.log_system_event("显示界面", f"检测到文件夹路径: {self.current_content}")
                frame = self._display_folder_images(frame, self.current_content)
            # 如果当前内容是单个图片路径
            elif isinstance(self.current_content, str) and os.path.exists(self.current_content):
                gesture_logger.log_system_event("显示界面", f"检测到图片文件路径: {self.current_content}")
                frame = self._display_single_image(frame, self.current_content)
            else:
                gesture_logger.log_system_event("显示界面", f"内容不是有效的路径: {self.current_content}")
            
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"显示图片内容异常: {str(e)}")
            return frame
    
    def _display_folder_images(self, frame: np.ndarray, folder_path: str) -> np.ndarray:
        """显示文件夹中最新的图片"""
        try:
            gesture_logger.log_system_event("显示界面", f"开始处理文件夹: {folder_path}")
            
            # 获取文件夹中的所有图片文件
            image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.gif')
            image_files = [f for f in os.listdir(folder_path) 
                          if f.lower().endswith(image_extensions)]
            
            gesture_logger.log_system_event("显示界面", f"找到图片文件: {image_files}")
            
            if not image_files:
                # 如果没有图片，显示提示信息
                gesture_logger.log_system_event("显示界面", "文件夹中没有找到图片文件")
                cv2.putText(frame, "No images found in folder", 
                           (50, self.screen_height // 2), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                return frame
            
            # 获取最新的图片（按修改时间排序）
            image_paths = [os.path.join(folder_path, f) for f in image_files]
            latest_image = max(image_paths, key=os.path.getmtime)
            
            gesture_logger.log_system_event("显示界面", f"选择最新图片: {latest_image}")
            
            # 显示最新图片
            frame = self._display_single_image(frame, latest_image)
            
            # 显示图片信息
            info_text = f"Latest: {os.path.basename(latest_image)}"
            cv2.putText(frame, info_text, (50, 50), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"显示文件夹最新图片异常: {str(e)}")
            return frame
    
    def _display_folder_image_only(self, folder_path: str) -> np.ndarray:
        """只显示文件夹中最新的图片，不添加任何其他信息"""
        try:
            gesture_logger.log_system_event("显示界面", f"只显示文件夹最新图片: {folder_path}")
            
            # 获取文件夹中的所有图片文件
            image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.gif')
            image_files = [f for f in os.listdir(folder_path) 
                          if f.lower().endswith(image_extensions)]
            
            if not image_files:
                gesture_logger.log_system_event("显示界面", "文件夹中没有找到图片文件")
                return self._create_default_background()
            
            # 获取最新的图片（按修改时间排序）
            image_paths = [os.path.join(folder_path, f) for f in image_files]
            latest_image = max(image_paths, key=os.path.getmtime)
            
            gesture_logger.log_system_event("显示界面", f"选择最新图片: {latest_image}")
            
            # 显示最新图片
            return self._display_single_image_only(latest_image)
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"只显示文件夹最新图片异常: {str(e)}")
            return self._create_default_background()

    def _display_single_image_only(self, image_path: str) -> np.ndarray:
        """只显示单张图片，不添加任何其他信息 - 性能优化版本"""
        try:
            gesture_logger.log_system_event("显示界面", f"只显示图片: {image_path}")
            
            # 优先使用新的图片处理器
            processed_img = self.image_processor.get_processed_image(image_path)
            if processed_img is not None:
                gesture_logger.log_system_event("显示界面", "使用图片处理器的缓存")
                return self._render_image_to_frame(processed_img)
            
            # 回退到旧缓存系统
            cached_img = self._get_cached_image(image_path)
            if cached_img is not None:
                gesture_logger.log_system_event("显示界面", "使用旧缓存系统")
                return self._render_image_to_frame(cached_img)
            
            # 加载并处理图片
            processed_img = self.image_processor._load_and_process_image(
                image_path, self.screen_width, self.screen_height
            )
            
            if processed_img is not None:
                gesture_logger.log_system_event("显示界面", f"图片处理成功，尺寸: {processed_img.shape}")
                
                # 缓存到图片处理器
                self.image_processor._cache_processed_image(image_path, processed_img)
                
                # 渲染图片到帧
                return self._render_image_to_frame(processed_img)
            else:
                gesture_logger.log_error("显示界面", f"图片加载失败: {image_path}")
                return self._create_default_background()
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"只显示单张图片异常: {str(e)}")
            return self._create_default_background()

    def _display_single_image(self, frame: np.ndarray, image_path: str) -> np.ndarray:
        """显示单张图片 - 优化版本"""
        try:
            gesture_logger.log_system_event("显示界面", f"开始加载图片: {image_path}")
            
            # 检查图片缓存
            cached_img = self._get_cached_image(image_path)
            if cached_img is not None:
                gesture_logger.log_system_event("显示界面", "使用缓存的图片")
                return self._render_image_to_frame_with_background(cached_img, frame)
            
            # 加载图片 - 使用PIL来处理中文路径
            from PIL import Image
            
            # 使用PIL加载图片（支持中文路径）
            pil_img = Image.open(image_path)
            # 转换为OpenCV格式
            img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
            
            if img is not None:
                gesture_logger.log_system_event("显示界面", f"图片加载成功，尺寸: {img.shape}")
                
                # 缓存图片
                self._cache_image(image_path, img)
                
                # 渲染图片到现有帧
                return self._render_image_to_frame_with_background(img, frame)
            else:
                # 如果图片加载失败，显示错误信息
                gesture_logger.log_error("显示界面", f"图片加载失败: {image_path}")
                cv2.putText(frame, f"Failed to load: {os.path.basename(image_path)}", 
                           (50, self.screen_height // 2), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"显示单张图片异常: {str(e)}")
            return frame
    
    def _display_text_content(self, frame: np.ndarray) -> np.ndarray:
        """显示文本内容"""
        try:
            if isinstance(self.current_content, str):
                # 分行显示文本
                lines = self.current_content.split('\n')
                y_start = 200
                line_height = 40
                
                for i, line in enumerate(lines[:10]):  # 最多显示10行
                    y_pos = y_start + i * line_height
                    if y_pos < self.screen_height - 50:
                        cv2.putText(frame, line, (50, y_pos), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"显示文本内容异常: {str(e)}")
            return frame
    
    def _add_status_info(self, frame: np.ndarray) -> np.ndarray:
        """添加状态信息"""
        try:
            # 显示系统状态
            status_text = f"Display: {'ON' if self.display_enabled else 'OFF'}"
            cv2.putText(frame, status_text, (50, self.screen_height - 50), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # 显示手势状态
            with self.update_lock:
                active_gestures = [k for k, v in self.gesture_icon_states.items() if v['visible']]
                if active_gestures:
                    gesture_text = f"Active: {', '.join(active_gestures)}"
                    cv2.putText(frame, gesture_text, (50, self.screen_height - 20), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"添加状态信息异常: {str(e)}")
            return frame
    
    def show_gesture_icon(self, gesture_type: str, hand_position: Optional[Tuple[float, float]] = None):
        """
        显示手势图标 - 启动漂浮动画（支持动画队列，不会覆盖正在进行的动画）
        
        Args:
            gesture_type (str): 手势类型
            hand_position (Optional[Tuple[float, float]]): 手部位置 (归一化坐标)，None时使用默认位置
        """
        try:
            with self.update_lock:
                # 创建新的动画实例，而不是覆盖现有状态
                animation_id = f"{gesture_type}_{int(time.time() * 1000)}"
                
                # 根据手部位置计算显示位置
                if hand_position is not None:
                    display_x, display_y = self.get_gesture_display_position(hand_position)
                    gesture_logger.log_system_event("手势图标", 
                        f"手部位置: {hand_position} -> 显示位置: ({display_x}, {display_y})")
                else:
                    # 默认从屏幕中央偏下位置开始（更显眼的位置）
                    display_x = self.screen_width // 2
                    display_y = int(self.screen_height * 0.7)  # 屏幕高度的70%位置
                    gesture_logger.log_system_event("手势图标", 
                        f"默认位置: ({display_x}, {display_y})")
                
                # 创建新的动画状态
                new_animation = {
                    'id': animation_id,
                    'gesture_type': gesture_type,
                    'visible': True,
                    'start_time': time.time(),
                    'duration': self.icon_duration,
                    'start_x': display_x,
                    'current_x': display_x,
                    'start_y': display_y,
                    'current_y': display_y,
                    'icon_size': self.icon_size,
                    'color': (0, 255, 0) if gesture_type == 'thumbs_up' else (0, 255, 255),
                    'text': '👍' if gesture_type == 'thumbs_up' else 'OK'
                }
                
                # 添加到动画队列
                self.animation_queue.append(new_animation)
                
                # 限制同时动画数量
                if len(self.animation_queue) > self.max_concurrent_animations:
                    # 移除最旧的动画
                    self.animation_queue.pop(0)
                
                gesture_logger.log_system_event("显示界面", 
                    f"启动{gesture_type}手势图标漂浮动画，位置: ({display_x}, {display_y})，动画ID: {animation_id}")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"显示手势图标异常: {str(e)}")
    
    def hide_gesture_icon(self, gesture_type: str):
        """隐藏手势图标"""
        try:
            with self.update_lock:
                if gesture_type in self.gesture_icon_states:
                    self.gesture_icon_states[gesture_type]['visible'] = False
                    
                    gesture_logger.log_system_event("显示界面", f"隐藏{gesture_type}手势图标")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"隐藏手势图标异常: {str(e)}")
    
    def update_content(self, content_data: Dict[str, Any]):
        """
        更新显示内容
        
        Args:
            content_data: 内容数据
        """
        try:
            with self.update_lock:
                # 如果当前内容为空，初始化一个空的内容结构
                if self.current_content is None:
                    self.current_content = {
                        'background': None,
                        'gesture_icons': {},
                        'text_overlays': []
                    }
                
                # 更新背景
                if 'background' in content_data:
                    self.current_content['background'] = content_data['background']
                
                # 更新手势图标
                if 'gesture_icons' in content_data:
                    if 'gesture_icons' not in self.current_content:
                        self.current_content['gesture_icons'] = {}
                    self.current_content['gesture_icons'].update(content_data['gesture_icons'])
                
                # 更新文本覆盖层
                if 'text_overlays' in content_data:
                    self.current_content['text_overlays'] = content_data['text_overlays']
                
                gesture_logger.log_system_event("显示界面", "更新显示内容")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"更新内容异常: {str(e)}")
    
    def show_content(self, content, content_type: str = 'text'):
        """显示内容"""
        try:
            with self.update_lock:
                self.current_content = content
                self.content_type = content_type
                
                gesture_logger.log_system_event("显示界面", f"显示{content_type}内容")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"显示内容异常: {str(e)}")
    
    def hide_content(self):
        """隐藏内容"""
        try:
            with self.update_lock:
                self.current_content = None
                self.content_type = None
                
                gesture_logger.log_system_event("显示界面", "隐藏内容")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"隐藏内容异常: {str(e)}")
    
    def is_display_active(self) -> bool:
        """检查显示是否激活"""
        return self.display_enabled and self.is_running
    
    def is_window_closed(self) -> bool:
        """检查窗口是否被用户关闭"""
        return self.window_closed
    
    def _exit_fullscreen(self):
        """退出全屏模式，切换到小窗口模式"""
        try:
            # 切换到窗口模式
            cv2.setWindowProperty('Gesture Display System', cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_NORMAL)
            
            # 设置窗口大小
            cv2.resizeWindow('Gesture Display System', self.window_width, self.window_height)
            
            # 显示鼠标光标
            self._show_mouse_cursor()
            
            gesture_logger.log_system_event("显示界面", "退出全屏模式，切换到小窗口，鼠标已显示")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"退出全屏模式异常: {str(e)}")
    
    def _enter_fullscreen(self):
        """进入全屏模式"""
        try:
            # 切换到全屏模式
            cv2.setWindowProperty('Gesture Display System', cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
            
            # 隐藏鼠标光标
            self._hide_mouse_cursor()
            
            gesture_logger.log_system_event("显示界面", "进入全屏模式，鼠标已隐藏")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"进入全屏模式异常: {str(e)}")
    
    def _toggle_fullscreen(self):
        """切换全屏模式（保留兼容性）"""
        try:
            # 获取当前全屏状态
            current_fullscreen = cv2.getWindowProperty('Gesture Display System', cv2.WND_PROP_FULLSCREEN)
            
            if current_fullscreen == cv2.WINDOW_FULLSCREEN:
                # 当前是全屏，切换到窗口模式
                self._exit_fullscreen()
            else:
                # 当前是窗口模式，切换到全屏
                self._enter_fullscreen()
                
        except Exception as e:
            gesture_logger.log_error("显示界面", f"切换全屏模式异常: {str(e)}")
    
    def _detect_screen_resolution(self) -> Tuple[int, int]:
        """
        自动检测屏幕分辨率
        支持多种检测方法，确保兼容性
        
        Returns:
            Tuple[int, int]: (宽度, 高度)
        """
        try:
            # 方法1：使用tkinter检测（最可靠）
            root = tk.Tk()
            root.withdraw()  # 隐藏窗口
            screen_width = root.winfo_screenwidth()
            screen_height = root.winfo_screenheight()
            root.destroy()
            
            gesture_logger.log_system_event("显示界面", f"检测到屏幕分辨率: {screen_width}x{screen_height}")
            return screen_width, screen_height
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"tkinter检测失败: {str(e)}")
            
        try:
            # 方法2：使用OpenCV检测
            cap = cv2.VideoCapture(0)
            if cap.isOpened():
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                cap.release()
                gesture_logger.log_system_event("显示界面", f"OpenCV检测到分辨率: {width}x{height}")
                return width, height
        except Exception as e:
            gesture_logger.log_error("显示界面", f"OpenCV检测失败: {str(e)}")
        
        # 方法3：使用系统环境变量
        try:
            import os
            if 'DISPLAY' in os.environ:
                # Linux系统
                import subprocess
                result = subprocess.run(['xrandr'], capture_output=True, text=True)
                if result.returncode == 0:
                    lines = result.stdout.split('\n')
                    for line in lines:
                        if '*' in line:
                            parts = line.split()
                            for part in parts:
                                if 'x' in part and part.replace('x', '').replace('+', '').replace('*', '').isdigit():
                                    width, height = map(int, part.split('x'))
                                    gesture_logger.log_system_event("显示界面", f"xrandr检测到分辨率: {width}x{height}")
                                    return width, height
        except Exception as e:
            gesture_logger.log_error("显示界面", f"系统检测失败: {str(e)}")
        
        # 默认值：4K分辨率（适合大屏幕电视）
        default_width, default_height = 3840, 2160
        gesture_logger.log_system_event("显示界面", f"使用默认分辨率: {default_width}x{default_height}")
        return default_width, default_height
    
    def _detect_device_type(self) -> str:
        """
        检测设备类型，用于调整显示参数
        
        Returns:
            str: 设备类型 ('ultra_large', 'large', 'standard', 'small')
        """
        # 计算屏幕对角线尺寸（英寸）
        diagonal_pixels = (self.screen_width ** 2 + self.screen_height ** 2) ** 0.5
        
        # 根据分辨率判断设备类型
        if self.screen_width >= 3840:  # 4K及以上
            if diagonal_pixels >= 5000:  # 100寸电视约5000像素对角线
                return 'ultra_large'  # 超大屏幕（100寸电视）
            else:
                return 'large'  # 大屏幕（4K显示器）
        elif self.screen_width >= 2560:  # 2K
            return 'large'  # 大屏幕
        elif self.screen_width >= 1920:  # 1080p
            return 'standard'  # 标准屏幕
        else:
            return 'small'  # 小屏幕
    
    def _adjust_parameters_for_device(self):
        """根据设备类型调整显示参数"""
        device_configs = {
            'ultra_large': {  # 100寸电视等超大屏幕
                'icon_size': 120,
                'font_size': 60,
                'icon_duration': 3.0,  # 统一调整为3秒
                'window_width': min(1600, self.screen_width),
                'window_height': min(900, self.screen_height),
                'floating_distance': 200,
                'animation_speed': 1.2
            },
            'large': {  # 4K/2K显示器
                'icon_size': 80,
                'font_size': 40,
                'icon_duration': 3.0,  # 统一调整为3秒
                'window_width': min(1200, self.screen_width),
                'window_height': min(800, self.screen_height),
                'floating_distance': 150,
                'animation_speed': 1.0
            },
            'standard': {  # 1080p显示器
                'icon_size': 60,
                'font_size': 30,
                'icon_duration': 3.0,  # 保持3秒
                'window_width': min(800, self.screen_width),
                'window_height': min(600, self.screen_height),
                'floating_distance': 100,
                'animation_speed': 0.8
            },
            'small': {  # 小屏幕设备
                'icon_size': 40,
                'font_size': 20,
                'icon_duration': 3.0,  # 统一调整为3秒
                'window_width': min(600, self.screen_width),
                'window_height': min(400, self.screen_height),
                'floating_distance': 80,
                'animation_speed': 0.6
            }
        }
        
        config = device_configs.get(self.device_type, device_configs['standard'])
        
        # 应用配置
        self.icon_size = config['icon_size']
        self.font_size = config['font_size']
        self.icon_duration = config['icon_duration']
        self.window_width = config['window_width']
        self.window_height = config['window_height']
        self.floating_distance = config['floating_distance']
        self.animation_speed = config['animation_speed']
        
        gesture_logger.log_system_event("显示界面", 
            f"设备类型: {self.device_type}, 图标大小: {self.icon_size}, 字体大小: {self.font_size}")
    
    def normalize_to_screen_coords(self, normalized_x: float, normalized_y: float) -> Tuple[int, int]:
        """
        将归一化坐标转换为屏幕坐标
        
        Args:
            normalized_x (float): 归一化X坐标 (0-1)
            normalized_y (float): 归一化Y坐标 (0-1)
            
        Returns:
            Tuple[int, int]: 屏幕坐标 (x, y)
        """
        # MediaPipe坐标系统：X(0-1, 左到右), Y(0-1, 上到下)
        # 屏幕坐标系统：X(0-width, 左到右), Y(0-height, 上到下)
        # 需要翻转X坐标来匹配屏幕坐标系统
        flipped_x = 1.0 - normalized_x
        screen_x = int(flipped_x * self.screen_width)
        screen_y = int(normalized_y * self.screen_height)
        
        # 确保坐标在屏幕范围内
        screen_x = max(0, min(screen_x, self.screen_width - 1))
        screen_y = max(0, min(screen_y, self.screen_height - 1))
        
        return screen_x, screen_y
    
    def get_gesture_display_position(self, hand_position: Tuple[float, float]) -> Tuple[int, int]:
        """
        根据手部位置计算手势动画显示位置
        允许图标超出屏幕边界，实现向上漂浮出屏幕的效果
        
        Args:
            hand_position (Tuple[float, float]): 手部归一化位置 (x, y)
            
        Returns:
            Tuple[int, int]: 动画起始位置 (x, y)
        """
        # 将手部位置转换为屏幕坐标
        hand_x, hand_y = self.normalize_to_screen_coords(hand_position[0], hand_position[1])
        
        # 只限制左右边界，允许上下超出屏幕
        # 为图标留出足够的边距
        margin = self.icon_size + 20
        display_x = max(margin, min(hand_x, self.screen_width - margin))
        # 移除Y坐标的边界限制，允许图标向上漂浮出屏幕
        display_y = hand_y
        
        return display_x, display_y
    
    def _get_cached_image(self, image_path: str) -> Optional[np.ndarray]:
        """获取缓存的图片"""
        try:
            if image_path in self.image_cache:
                # 更新访问时间
                self.image_cache[image_path]['last_access'] = time.time()
                return self.image_cache[image_path]['image']
            return None
        except Exception as e:
            gesture_logger.log_error("显示界面", f"获取缓存图片异常: {str(e)}")
            return None
    
    def _cache_image(self, image_path: str, image: np.ndarray):
        """缓存图片"""
        try:
            # 检查内存使用情况
            self._check_memory_usage()
            
            # 如果缓存已满，清理最旧的图片
            if len(self.image_cache) >= self.cache_max_size:
                self._cleanup_old_cache()
            
            # 计算图片内存使用量
            image_memory = image.nbytes
            
            # 如果单张图片太大，不缓存
            if image_memory > self.cache_max_memory // 2:
                gesture_logger.log_system_event("显示界面", f"图片太大，不缓存: {image_memory} bytes")
                return
            
            # 添加到缓存
            self.image_cache[image_path] = {
                'image': image.copy(),
                'last_access': time.time(),
                'memory_usage': image_memory
            }
            
            gesture_logger.log_system_event("显示界面", f"图片已缓存: {image_path}")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"缓存图片异常: {str(e)}")
    
    def _cleanup_old_cache(self):
        """清理旧的缓存"""
        try:
            if not self.image_cache:
                return
            
            # 按最后访问时间排序，删除最旧的
            sorted_cache = sorted(self.image_cache.items(), 
                                key=lambda x: x[1]['last_access'])
            
            # 删除最旧的50%缓存
            delete_count = len(sorted_cache) // 2
            for i in range(delete_count):
                key = sorted_cache[i][0]
                del self.image_cache[key]
            
            gesture_logger.log_system_event("显示界面", f"清理了 {delete_count} 个缓存图片")
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"清理缓存异常: {str(e)}")
    
    def _check_memory_usage(self):
        """检查内存使用情况"""
        try:
            current_time = time.time()
            if current_time - self.last_memory_check < self.memory_check_interval:
                return
            
            self.last_memory_check = current_time
            
            # 计算当前缓存内存使用量
            total_cache_memory = sum(item['memory_usage'] for item in self.image_cache.values())
            
            # 如果内存使用超过限制，清理缓存
            if total_cache_memory > self.cache_max_memory:
                gesture_logger.log_system_event("显示界面", f"内存使用超限，清理缓存: {total_cache_memory} bytes")
                self._cleanup_old_cache()
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"检查内存使用异常: {str(e)}")
    
    def _render_image_to_frame(self, img: np.ndarray) -> np.ndarray:
        """将图片渲染到帧中 - 修复位置计算问题"""
        try:
            img_height, img_width = img.shape[:2]
            gesture_logger.log_system_event("显示界面", f"渲染图片: {img.shape}")
            
            # 创建纯黑色全屏背景
            frame = np.full((self.screen_height, self.screen_width, 3), self.background_color, dtype=np.uint8)
            
            # 计算图片在屏幕中的位置和大小
            if img_width > self.screen_width or img_height > self.screen_height:
                # 图片太大，需要缩放
                scale_x = self.screen_width / img_width
                scale_y = self.screen_height / img_height
                scale = min(scale_x, scale_y)  # 保持宽高比
                
                new_width = int(img_width * scale)
                new_height = int(img_height * scale)
                
                # 缩放图片
                img_resized = cv2.resize(img, (new_width, new_height))
                
                # 计算居中位置
                x_offset = (self.screen_width - new_width) // 2
                y_offset = (self.screen_height - new_height) // 2
                
                gesture_logger.log_system_event("显示界面", f"图片缩放: {img.shape} -> {img_resized.shape}, 位置: ({x_offset}, {y_offset})")
                
                # 将缩放后的图片放到背景上
                if x_offset >= 0 and y_offset >= 0 and x_offset + new_width <= self.screen_width and y_offset + new_height <= self.screen_height:
                    frame[y_offset:y_offset+new_height, x_offset:x_offset+new_width] = img_resized
                    gesture_logger.log_system_event("显示界面", "图片已正确渲染到背景")
                else:
                    gesture_logger.log_system_event("显示界面", f"图片位置超出边界: x={x_offset}, y={y_offset}, w={new_width}, h={new_height}")
                    # 如果位置超出边界，使用安全的位置
                    safe_x = max(0, min(x_offset, self.screen_width - new_width))
                    safe_y = max(0, min(y_offset, self.screen_height - new_height))
                    frame[safe_y:safe_y+new_height, safe_x:safe_x+new_width] = img_resized
                    gesture_logger.log_system_event("显示界面", f"使用安全位置: ({safe_x}, {safe_y})")
            else:
                # 图片适合屏幕，直接居中显示
                x_offset = (self.screen_width - img_width) // 2
                y_offset = (self.screen_height - img_height) // 2
                
                gesture_logger.log_system_event("显示界面", f"图片居中显示: 位置({x_offset}, {y_offset})")
                
                # 确保位置有效
                if x_offset >= 0 and y_offset >= 0:
                    frame[y_offset:y_offset+img_height, x_offset:x_offset+img_width] = img
                    gesture_logger.log_system_event("显示界面", "图片已正确居中显示")
                else:
                    gesture_logger.log_system_event("显示界面", f"图片位置无效: x={x_offset}, y={y_offset}")
                    # 使用安全位置
                    safe_x = max(0, min(x_offset, self.screen_width - img_width))
                    safe_y = max(0, min(y_offset, self.screen_height - img_height))
                    frame[safe_y:safe_y+img_height, safe_x:safe_x+img_width] = img
                    gesture_logger.log_system_event("显示界面", f"使用安全位置: ({safe_x}, {safe_y})")
            
            return frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"渲染图片到帧异常: {str(e)}")
            return self._create_default_background()
    
    def _render_image_to_frame_with_background(self, img: np.ndarray, background_frame: np.ndarray) -> np.ndarray:
        """将图片渲染到现有背景帧中 - 修复位置计算问题"""
        try:
            img_height, img_width = img.shape[:2]
            gesture_logger.log_system_event("显示界面", f"渲染图片到背景: {img.shape}")
            
            # 计算图片在屏幕中的位置和大小
            if img_width > self.screen_width or img_height > self.screen_height:
                # 图片太大，需要缩放
                scale_x = self.screen_width / img_width
                scale_y = self.screen_height / img_height
                scale = min(scale_x, scale_y)  # 保持宽高比
                
                new_width = int(img_width * scale)
                new_height = int(img_height * scale)
                
                # 缩放图片
                img_resized = cv2.resize(img, (new_width, new_height))
                
                # 计算居中位置
                x_offset = (self.screen_width - new_width) // 2
                y_offset = (self.screen_height - new_height) // 2
                
                gesture_logger.log_system_event("显示界面", f"图片缩放: {img.shape} -> {img_resized.shape}, 位置: ({x_offset}, {y_offset})")
                
                # 将缩放后的图片放到背景上
                if x_offset >= 0 and y_offset >= 0 and x_offset + new_width <= self.screen_width and y_offset + new_height <= self.screen_height:
                    background_frame[y_offset:y_offset+new_height, x_offset:x_offset+new_width] = img_resized
                    gesture_logger.log_system_event("显示界面", "图片已正确渲染到背景")
                else:
                    gesture_logger.log_system_event("显示界面", f"图片位置超出边界: x={x_offset}, y={y_offset}, w={new_width}, h={new_height}")
                    # 如果位置超出边界，使用安全的位置
                    safe_x = max(0, min(x_offset, self.screen_width - new_width))
                    safe_y = max(0, min(y_offset, self.screen_height - new_height))
                    background_frame[safe_y:safe_y+new_height, safe_x:safe_x+new_width] = img_resized
                    gesture_logger.log_system_event("显示界面", f"使用安全位置: ({safe_x}, {safe_y})")
            else:
                # 图片适合屏幕，直接居中显示
                x_offset = (self.screen_width - img_width) // 2
                y_offset = (self.screen_height - img_height) // 2
                
                gesture_logger.log_system_event("显示界面", f"图片居中显示: 位置({x_offset}, {y_offset})")
                
                # 确保位置有效
                if x_offset >= 0 and y_offset >= 0:
                    background_frame[y_offset:y_offset+img_height, x_offset:x_offset+img_width] = img
                    gesture_logger.log_system_event("显示界面", "图片已正确居中显示")
                else:
                    gesture_logger.log_system_event("显示界面", f"图片位置无效: x={x_offset}, y={y_offset}")
                    # 使用安全位置
                    safe_x = max(0, min(x_offset, self.screen_width - img_width))
                    safe_y = max(0, min(y_offset, self.screen_height - img_height))
                    background_frame[safe_y:safe_y+img_height, safe_x:safe_x+img_width] = img
                    gesture_logger.log_system_event("显示界面", f"使用安全位置: ({safe_x}, {safe_y})")
            
            return background_frame
            
        except Exception as e:
            gesture_logger.log_error("显示界面", f"渲染图片到背景异常: {str(e)}")
            return background_frame
    
    def clear_image_cache(self):
        """清理图片缓存"""
        try:
            self.image_cache.clear()
            gesture_logger.log_system_event("显示界面", "图片缓存已清理")
        except Exception as e:
            gesture_logger.log_error("显示界面", f"清理图片缓存异常: {str(e)}")
    
    def preload_images(self, image_paths: List[str]):
        """预加载图片列表"""
        try:
            self.image_processor.preload_images(image_paths, self.screen_width, self.screen_height)
            gesture_logger.log_system_event("显示界面", f"开始预加载 {len(image_paths)} 张图片")
        except Exception as e:
            gesture_logger.log_error("显示界面", f"预加载图片异常: {str(e)}")
    
    def get_memory_usage(self) -> dict:
        """获取内存使用情况"""
        try:
            # 获取图片处理器的统计信息
            processor_stats = self.image_processor.get_cache_stats()
            
            # 获取旧缓存系统的统计信息
            total_cache_memory = sum(item['memory_usage'] for item in self.image_cache.values())
            
            return {
                'processor_cache_size': processor_stats['cache_size'],
                'processor_memory': processor_stats['memory_usage'],
                'old_cache_size': len(self.image_cache),
                'old_cache_memory': total_cache_memory,
                'total_memory': processor_stats['memory_usage'] + total_cache_memory,
                'max_memory': self.cache_max_memory,
                'preload_running': processor_stats['preload_running']
            }
        except Exception as e:
            gesture_logger.log_error("显示界面", f"获取内存使用情况异常: {str(e)}")
            return {'processor_cache_size': 0, 'processor_memory': 0, 'old_cache_size': 0, 'old_cache_memory': 0, 'total_memory': 0, 'max_memory': 0, 'preload_running': False}
    
    def clear_all_cache(self):
        """清理所有缓存"""
        try:
            self.image_processor.clear_cache()
            self.clear_image_cache()
            gesture_logger.log_system_event("显示界面", "所有缓存已清理")
        except Exception as e:
            gesture_logger.log_error("显示界面", f"清理所有缓存异常: {str(e)}")
    
    def stop_preload(self):
        """停止预加载"""
        try:
            self.image_processor.stop_preload()
            gesture_logger.log_system_event("显示界面", "预加载已停止")
        except Exception as e:
            gesture_logger.log_error("显示界面", f"停止预加载异常: {str(e)}")
    
    def _hide_mouse_cursor(self):
        """隐藏鼠标光标"""
        try:
            import ctypes
            import ctypes.wintypes
            
            # Windows API 隐藏鼠标光标
            if hasattr(ctypes, 'windll'):
                ctypes.windll.user32.ShowCursor(False)
                gesture_logger.log_system_event("显示界面", "鼠标光标已隐藏")
            else:
                gesture_logger.log_system_event("显示界面", "当前系统不支持隐藏鼠标光标")
                
        except Exception as e:
            gesture_logger.log_error("显示界面", f"隐藏鼠标光标异常: {str(e)}")
    
    def _show_mouse_cursor(self):
        """显示鼠标光标"""
        try:
            import ctypes
            
            # Windows API 显示鼠标光标
            if hasattr(ctypes, 'windll'):
                ctypes.windll.user32.ShowCursor(True)
                gesture_logger.log_system_event("显示界面", "鼠标光标已显示")
            else:
                gesture_logger.log_system_event("显示界面", "当前系统不支持显示鼠标光标")
                
        except Exception as e:
            gesture_logger.log_error("显示界面", f"显示鼠标光标异常: {str(e)}")
