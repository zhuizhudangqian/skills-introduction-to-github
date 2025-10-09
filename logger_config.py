"""
日志配置模块
负责系统日志的配置和管理
"""

import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler


class GestureLogger:
    """手势识别系统日志管理器"""
    
    def __init__(self, log_dir="logs"):
        """
        初始化日志管理器
        
        Args:
            log_dir (str): 日志文件存储目录
        """
        self.log_dir = log_dir
        self._setup_logger()
    
    def _setup_logger(self):
        """设置日志配置"""
        # 确保日志目录存在
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir)
        
        # 创建主日志器
        self.logger = logging.getLogger('gesture_system')
        self.logger.setLevel(logging.INFO)
        
        # 避免重复添加处理器
        if not self.logger.handlers:
            # 创建格式化器
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            
            # 文件处理器 - 按日期轮转
            log_file = os.path.join(self.log_dir, f'gesture_system_{datetime.now().strftime("%Y%m%d")}.log')
            file_handler = RotatingFileHandler(
                log_file, 
                maxBytes=10*1024*1024,  # 10MB
                backupCount=5,
                encoding='utf-8'
            )
            file_handler.setLevel(logging.INFO)
            file_handler.setFormatter(formatter)
            
            # 控制台处理器
            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            console_handler.setFormatter(formatter)
            
            # 添加处理器
            self.logger.addHandler(file_handler)
            self.logger.addHandler(console_handler)
    
    def log_gesture_detected(self, gesture_type, confidence=None):
        """
        记录手势检测事件
        
        Args:
            gesture_type (str): 检测到的手势类型
            confidence (float): 置信度（可选）
        """
        message = f"检测到手势: {gesture_type}"
        if confidence:
            message += f" (置信度: {confidence:.2f})"
        
        self.logger.info(message)
    
    def log_system_event(self, event_type, message):
        """
        记录系统事件
        
        Args:
            event_type (str): 事件类型
            message (str): 事件描述
        """
        self.logger.info(f"[{event_type}] {message}")
    
    def log_error(self, error_type, message, exception=None):
        """
        记录错误事件
        
        Args:
            error_type (str): 错误类型
            message (str): 错误描述
            exception (Exception): 异常对象（可选）
        """
        error_msg = f"[{error_type}] {message}"
        if exception:
            error_msg += f" - 异常: {str(exception)}"
        
        self.logger.error(error_msg)
    
    def log_content_update(self, content_type, file_path):
        """
        记录内容更新事件
        
        Args:
            content_type (str): 内容类型
            file_path (str): 文件路径
        """
        self.logger.info(f"内容更新: {content_type} - {file_path}")
    
    def log_web_admin_action(self, action, details):
        """
        记录Web管理操作
        
        Args:
            action (str): 操作类型
            details (str): 操作详情
        """
        self.logger.info(f"Web管理操作: {action} - {details}")


# 创建全局日志实例
gesture_logger = GestureLogger()
