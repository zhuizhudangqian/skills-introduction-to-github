"""
内容管理模块
负责监控本地文件夹变化，自动更新内容
支持图片、文本等多种格式
"""

import os
import time
import threading
from typing import Dict, List, Optional, Callable
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from PIL import Image, ImageDraw, ImageFont
import json
from logger_config import gesture_logger


class ContentManager:
    """内容管理器类"""
    
    def __init__(self, content_dir="content"):
        """
        初始化内容管理器
        
        Args:
            content_dir (str): 内容文件夹路径
        """
        self.content_dir = content_dir
        self.images_dir = os.path.join(content_dir, "images")
        self.texts_dir = os.path.join(content_dir, "texts")
        
        # 确保目录存在
        self._ensure_directories()
        
        # 内容缓存
        self.content_cache = {
            'images': {},
            'texts': {},
            'gesture_icons': {}
        }
        
        # 文件监控
        self.observer = None
        self.event_handler = None
        
        # 内容更新回调
        self.content_update_callback = None
        
        # 加载初始内容
        self._load_all_content()
        
        gesture_logger.log_system_event("内容管理器", "初始化完成")
    
    def _ensure_directories(self):
        """确保必要的目录存在"""
        directories = [self.content_dir, self.images_dir, self.texts_dir]
        for directory in directories:
            if not os.path.exists(directory):
                os.makedirs(directory)
                gesture_logger.log_system_event("内容管理器", f"创建目录: {directory}")
    
    def _load_all_content(self):
        """加载所有内容文件"""
        self._load_images()
        self._load_texts()
        self._create_gesture_icons()
    
    def _load_images(self):
        """加载图片内容"""
        try:
            self.content_cache['images'] = {}
            
            if os.path.exists(self.images_dir):
                for filename in os.listdir(self.images_dir):
                    if filename.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp')):
                        file_path = os.path.join(self.images_dir, filename)
                        try:
                            # 加载图片
                            image = Image.open(file_path)
                            # 转换为RGB模式（如果需要）
                            if image.mode != 'RGB':
                                image = image.convert('RGB')
                            
                            self.content_cache['images'][filename] = {
                                'path': file_path,
                                'image': image,
                                'size': image.size,
                                'last_modified': os.path.getmtime(file_path)
                            }
                            
                            gesture_logger.log_content_update("图片", filename)
                            
                        except Exception as e:
                            gesture_logger.log_error("内容管理器", f"加载图片失败 {filename}: {str(e)}")
            
            gesture_logger.log_system_event("内容管理器", f"加载了 {len(self.content_cache['images'])} 张图片")
            
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"加载图片内容异常: {str(e)}")
    
    def _load_texts(self):
        """加载文本内容"""
        try:
            self.content_cache['texts'] = {}
            
            if os.path.exists(self.texts_dir):
                for filename in os.listdir(self.texts_dir):
                    if filename.lower().endswith(('.txt', '.json')):
                        file_path = os.path.join(self.texts_dir, filename)
                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                if filename.endswith('.json'):
                                    content = json.load(f)
                                else:
                                    content = f.read()
                            
                            self.content_cache['texts'][filename] = {
                                'path': file_path,
                                'content': content,
                                'last_modified': os.path.getmtime(file_path)
                            }
                            
                            gesture_logger.log_content_update("文本", filename)
                            
                        except Exception as e:
                            gesture_logger.log_error("内容管理器", f"加载文本失败 {filename}: {str(e)}")
            
            gesture_logger.log_system_event("内容管理器", f"加载了 {len(self.content_cache['texts'])} 个文本文件")
            
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"加载文本内容异常: {str(e)}")
    
    def _create_gesture_icons(self):
        """创建手势图标"""
        try:
            # 创建点赞图标
            thumbs_up_icon = self._create_thumbs_up_icon()
            self.content_cache['gesture_icons']['thumbs_up'] = thumbs_up_icon
            
            # 创建OK图标
            ok_icon = self._create_ok_icon()
            self.content_cache['gesture_icons']['ok'] = ok_icon
            
            gesture_logger.log_system_event("内容管理器", "创建手势图标完成")
            
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"创建手势图标异常: {str(e)}")
    
    def _create_thumbs_up_icon(self, size=(100, 100)):
        """创建点赞图标"""
        try:
            # 创建透明背景图片
            icon = Image.new('RGBA', size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(icon)
            
            # 绘制点赞手势的简化图形
            # 拇指
            draw.ellipse([30, 20, 70, 60], fill=(0, 255, 0, 200), outline=(0, 200, 0, 255), width=3)
            # 手掌
            draw.ellipse([20, 50, 80, 90], fill=(0, 255, 0, 200), outline=(0, 200, 0, 255), width=3)
            
            # 添加文字
            try:
                font = ImageFont.truetype("arial.ttf", 16)
            except:
                font = ImageFont.load_default()
            
            draw.text((25, 95), "点赞", fill=(255, 255, 255, 255), font=font)
            
            return icon
            
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"创建点赞图标异常: {str(e)}")
            return None
    
    def _create_ok_icon(self, size=(100, 100)):
        """创建OK图标"""
        try:
            # 创建透明背景图片
            icon = Image.new('RGBA', size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(icon)
            
            # 绘制OK手势的简化图形
            # 圆形手势
            draw.ellipse([25, 25, 75, 75], fill=(255, 0, 0, 200), outline=(200, 0, 0, 255), width=3)
            
            # 添加文字
            try:
                font = ImageFont.truetype("arial.ttf", 16)
            except:
                font = ImageFont.load_default()
            
            draw.text((35, 80), "OK", fill=(255, 255, 255, 255), font=font)
            
            return icon
            
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"创建OK图标异常: {str(e)}")
            return None
    
    def get_content(self, content_type: str, filename: str = None):
        """
        获取内容
        
        Args:
            content_type (str): 内容类型 ('images', 'texts', 'gesture_icons')
            filename (str): 文件名（可选）
            
        Returns:
            内容数据或None
        """
        try:
            if content_type not in self.content_cache:
                return None
            
            if filename:
                return self.content_cache[content_type].get(filename)
            else:
                return self.content_cache[content_type]
                
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"获取内容异常: {str(e)}")
            return None
    
    def get_gesture_icon(self, gesture_type: str):
        """
        获取手势图标
        
        Args:
            gesture_type (str): 手势类型 ('thumbs_up', 'ok')
            
        Returns:
            PIL Image对象或None
        """
        return self.content_cache['gesture_icons'].get(gesture_type)
    
    def set_content_update_callback(self, callback: Callable):
        """
        设置内容更新回调函数
        
        Args:
            callback (Callable): 回调函数
        """
        self.content_update_callback = callback
    
    def _on_file_changed(self, event):
        """文件变化事件处理"""
        try:
            if event.is_directory:
                return
            
            file_path = event.src_path
            filename = os.path.basename(file_path)
            
            # 判断文件类型并重新加载
            if file_path.startswith(self.images_dir):
                self._load_images()
                gesture_logger.log_content_update("图片", f"文件变化: {filename}")
            elif file_path.startswith(self.texts_dir):
                self._load_texts()
                gesture_logger.log_content_update("文本", f"文件变化: {filename}")
            
            # 触发内容更新回调
            if self.content_update_callback:
                try:
                    self.content_update_callback()
                except Exception as e:
                    gesture_logger.log_error("内容管理器", f"内容更新回调异常: {str(e)}")
            
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"文件变化处理异常: {str(e)}")
    
    def start_file_monitoring(self):
        """开始文件监控"""
        try:
            self.event_handler = ContentFileHandler(self._on_file_changed)
            self.observer = Observer()
            self.observer.schedule(self.event_handler, self.content_dir, recursive=True)
            self.observer.start()
            
            gesture_logger.log_system_event("内容管理器", "开始文件监控")
            
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"启动文件监控失败: {str(e)}")
            # 如果文件监控启动失败，不影响系统运行
            gesture_logger.log_system_event("内容管理器", "文件监控启动失败，系统将继续运行")
    
    def stop_file_monitoring(self):
        """停止文件监控"""
        try:
            if self.observer:
                self.observer.stop()
                self.observer.join()
            
            gesture_logger.log_system_event("内容管理器", "停止文件监控")
            
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"停止文件监控异常: {str(e)}")
    
    def add_content_file(self, file_path: str, target_type: str) -> bool:
        """
        添加内容文件
        
        Args:
            file_path (str): 源文件路径
            target_type (str): 目标类型 ('images', 'texts')
            
        Returns:
            bool: 是否成功
        """
        try:
            if target_type == 'images':
                target_dir = self.images_dir
            elif target_type == 'texts':
                target_dir = self.texts_dir
            else:
                return False
            
            filename = os.path.basename(file_path)
            target_path = os.path.join(target_dir, filename)
            
            # 复制文件
            import shutil
            shutil.copy2(file_path, target_path)
            
            gesture_logger.log_web_admin_action("添加内容", f"{target_type}/{filename}")
            return True
            
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"添加内容文件异常: {str(e)}")
            return False
    
    def remove_content_file(self, filename: str, content_type: str) -> bool:
        """
        删除内容文件
        
        Args:
            filename (str): 文件名
            content_type (str): 内容类型
            
        Returns:
            bool: 是否成功
        """
        try:
            if content_type == 'images':
                target_dir = self.images_dir
            elif content_type == 'texts':
                target_dir = self.texts_dir
            else:
                return False
            
            file_path = os.path.join(target_dir, filename)
            if os.path.exists(file_path):
                os.remove(file_path)
                gesture_logger.log_web_admin_action("删除内容", f"{content_type}/{filename}")
                return True
            
            return False
            
        except Exception as e:
            gesture_logger.log_error("内容管理器", f"删除内容文件异常: {str(e)}")
            return False


class ContentFileHandler(FileSystemEventHandler):
    """内容文件监控处理器"""
    
    def __init__(self, callback):
        self.callback = callback
    
    def on_modified(self, event):
        if not event.is_directory:
            self.callback(event)
    
    def on_created(self, event):
        if not event.is_directory:
            self.callback(event)
    
    def on_deleted(self, event):
        if not event.is_directory:
            self.callback(event)
