"""
系统配置文件
包含所有系统参数和配置选项
"""

import os
from typing import Dict, Any

class SystemConfig:
    """系统配置类"""
    
    def __init__(self):
        """初始化配置"""
        self.config = {
            # 摄像头配置 - 提高分辨率以扩大检测范围
            'camera': {
                'index': 0,
                'width': 1280,  # 提高分辨率到720p
                'height': 720,
                'fps': 30
            },
            
            # 显示配置 - 针对75英寸4K电视优化
            'display': {
                'width': 3840,  # 4K宽度
                'height': 2160,  # 4K高度
                'fullscreen': True,
                'fps': 30,
                'tv_optimization': True,  # 电视优化模式
                'large_screen': True,  # 大屏幕模式
                'viewing_distance': 3.0,  # 观看距离3米
                'icon_scale_factor': 2.5,  # 图标放大倍数（适配大屏幕）
                'text_scale_factor': 2.0,  # 文字放大倍数
                'gesture_icon_size': 200,  # 手势图标大小（像素）
                'max_image_size': 50 * 1024 * 1024,  # 50MB图片限制
                'image_quality': 'high',  # 图片质量设置
                'smooth_scaling': True  # 平滑缩放
            },
            
            # Web服务器配置
            'web': {
                'host': '0.0.0.0',
                'port': 5000,
                'debug': False,
                'threaded': True
            },
            
            # 手势检测配置
            'gesture': {
                'detection_confidence': 0.7,
                'tracking_confidence': 0.5,
                'max_hands': 2,
                'cooldown_time': 1.0
            },
            
            # 文件监控配置
            'file_monitor': {
                'enabled': True,
                'recursive': True,
                'check_interval': 1.0
            },
            
            # 日志配置
            'logging': {
                'level': 'INFO',
                'max_size': 10 * 1024 * 1024,  # 10MB
                'backup_count': 5
            },
            
            # 内容配置 - 针对4K大屏幕优化
            'content': {
                'max_file_size': 50 * 1024 * 1024,  # 50MB（支持4K图片）
                'image_cache_size': 3,  # 缓存3张图片
                'memory_cleanup_interval': 300,  # 5分钟清理内存
                'preload_images': True,  # 预加载图片
                'image_compression': 85,  # 图片压缩质量（85%）
                'allowed_extensions': {
                    'images': ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff', '.webp'],
                    'texts': ['.txt', '.json']
                },
                '4k_optimization': True,  # 4K优化模式
                'large_screen_support': True  # 大屏幕支持
            }
        }
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值
        
        Args:
            key (str): 配置键，支持点号分隔的嵌套键
            default: 默认值
            
        Returns:
            配置值
        """
        try:
            keys = key.split('.')
            value = self.config
            
            for k in keys:
                value = value[k]
            
            return value
            
        except (KeyError, TypeError):
            return default
    
    def set(self, key: str, value: Any) -> bool:
        """
        设置配置值
        
        Args:
            key (str): 配置键
            value: 配置值
            
        Returns:
            bool: 是否成功
        """
        try:
            keys = key.split('.')
            config = self.config
            
            for k in keys[:-1]:
                if k not in config:
                    config[k] = {}
                config = config[k]
            
            config[keys[-1]] = value
            return True
            
        except Exception:
            return False
    
    def get_camera_config(self) -> Dict[str, Any]:
        """获取摄像头配置"""
        return self.config['camera']
    
    def get_display_config(self) -> Dict[str, Any]:
        """获取显示配置"""
        return self.config['display']
    
    def get_web_config(self) -> Dict[str, Any]:
        """获取Web服务器配置"""
        return self.config['web']
    
    def get_gesture_config(self) -> Dict[str, Any]:
        """获取手势检测配置"""
        return self.config['gesture']
    
    def get_file_monitor_config(self) -> Dict[str, Any]:
        """获取文件监控配置"""
        return self.config['file_monitor']
    
    def get_logging_config(self) -> Dict[str, Any]:
        """获取日志配置"""
        return self.config['logging']
    
    def get_content_config(self) -> Dict[str, Any]:
        """获取内容配置"""
        return self.config['content']


# 全局配置实例
system_config = SystemConfig()
