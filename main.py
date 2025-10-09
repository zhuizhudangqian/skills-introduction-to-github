"""
手势识别布告栏系统 - 主程序入口
整合所有模块，提供完整的系统功能
"""

import os
import sys
import time
import signal
import threading
from typing import Optional

# 导入自定义模块
from gesture_detector_improved import ImprovedGestureDetector
from content_manager import ContentManager
from display_interface_fixed import DisplayInterface
from web_admin import WebAdmin
from logger_config import gesture_logger
from tv_4k_optimizer import tv_4k_optimizer
from adaptive_config import get_adaptive_config, get_device_info, is_4k_capable, is_high_performance
from performance_monitor import performance_monitor


class GestureSystem:
    """手势识别布告栏系统主类"""
    
    def __init__(self):
        """初始化系统"""
        self.gesture_detector = None
        self.content_manager = None
        self.display_interface = None
        self.web_admin = None
        
        self.is_running = False
        self.shutdown_event = threading.Event()
        
        # 加载自适应配置
        self.adaptive_config = get_adaptive_config()
        self.device_info = get_device_info()
        
        # 系统配置 - 根据设备能力自适应调整
        self.config = {
            'camera_index': 0,
            'screen_width': self.adaptive_config.get('display', {}).get('width', 1920),
            'screen_height': self.adaptive_config.get('display', {}).get('height', 1080),
            'web_host': '0.0.0.0',
            'web_port': 5000,
            'use_improved_detector': True,  # 使用改进版手势检测器
            'tv_mode': self.adaptive_config.get('display', {}).get('tv_optimization', False),
            'large_screen': self.adaptive_config.get('display', {}).get('large_screen', False),
            '4k_optimization': self.adaptive_config.get('content', {}).get('4k_optimization', False),
            'viewing_distance': self.adaptive_config.get('display', {}).get('viewing_distance', 1.5),
            'icon_scale': self.adaptive_config.get('display', {}).get('icon_scale_factor', 1.0),
            'text_scale': self.adaptive_config.get('display', {}).get('text_scale_factor', 1.0),
            'gesture_icon_size': self.adaptive_config.get('display', {}).get('gesture_icon_size', 80),
            'max_image_size': self.adaptive_config.get('content', {}).get('max_file_size', 10 * 1024 * 1024),
            'image_cache_size': self.adaptive_config.get('content', {}).get('image_cache_size', 2),
            'memory_cleanup_interval': self.adaptive_config.get('content', {}).get('memory_cleanup_interval', 300),
            'preload_images': self.adaptive_config.get('content', {}).get('preload_images', False),
            'image_compression': self.adaptive_config.get('content', {}).get('image_compression', 75),
            'smooth_scaling': self.adaptive_config.get('display', {}).get('smooth_scaling', True),
            'performance_monitoring': True,  # 性能监控
            'auto_optimization': True  # 自动优化
        }
        
        gesture_logger.log_system_event("主系统", "初始化开始")
    
    def _setup_signal_handlers(self):
        """设置信号处理器"""
        def signal_handler(signum, frame):
            gesture_logger.log_system_event("主系统", f"接收到信号 {signum}，开始关闭系统")
            self.shutdown()
        
        signal.signal(signal.SIGINT, signal_handler)   # Ctrl+C
        signal.signal(signal.SIGTERM, signal_handler)  # 终止信号
    
    def _initialize_module_with_timeout(self, module_name, init_func, timeout=10.0):
        """使用超时机制初始化模块"""
        result = {'success': False, 'module': None, 'error': None}
        
        def init_module():
            try:
                result['module'] = init_func()
                result['success'] = True
            except Exception as e:
                result['error'] = str(e)
        
        # 在单独线程中初始化模块
        init_thread = threading.Thread(target=init_module, daemon=True)
        init_thread.start()
        init_thread.join(timeout=timeout)
        
        if init_thread.is_alive():
            gesture_logger.log_error("主系统", f"{module_name}初始化超时({timeout}秒)")
            return False, None, f"初始化超时({timeout}秒)"
        
        if result['success']:
            gesture_logger.log_system_event("主系统", f"{module_name}初始化成功")
            return True, result['module'], None
        else:
            gesture_logger.log_error("主系统", f"{module_name}初始化失败: {result['error']}")
            return False, None, result['error']

    def _initialize_modules(self):
        """初始化所有模块"""
        try:
            gesture_logger.log_system_event("主系统", "开始初始化模块")
            
            # 1. 初始化内容管理器 - 使用超时机制
            gesture_logger.log_system_event("主系统", "初始化内容管理器")
            success, content_manager, error = self._initialize_module_with_timeout(
                "内容管理器", 
                lambda: ContentManager(), 
                timeout=15.0
            )
            
            if success:
                self.content_manager = content_manager
                try:
                    self.content_manager.start_file_monitoring()
                except Exception as e:
                    gesture_logger.log_error("主系统", f"文件监控启动失败: {str(e)}")
                    # 文件监控失败不影响系统运行
            else:
                gesture_logger.log_error("主系统", f"内容管理器初始化失败: {error}")
                # 创建基本的内容管理器
                self.content_manager = ContentManager()
            
            # 2. 初始化显示界面 - 使用超时机制避免阻塞
            gesture_logger.log_system_event("主系统", "初始化显示界面")
            success, display_interface, error = self._initialize_module_with_timeout(
                "显示界面",
                lambda: DisplayInterface(
                    screen_width=self.config['screen_width'],
                    screen_height=self.config['screen_height']
                ),
                timeout=5.0  # 减少超时时间到5秒
            )
            
            if success:
                self.display_interface = display_interface
                # 启动显示界面
                try:
                    self.display_interface.start_display()
                    gesture_logger.log_system_event("主系统", "显示界面启动成功")
                except Exception as e:
                    gesture_logger.log_error("主系统", f"显示界面启动失败: {error}")
                    self.display_interface = None
            else:
                gesture_logger.log_error("主系统", f"显示界面初始化失败: {error}")
                # 显示界面初始化失败，但不影响其他模块运行
                self.display_interface = None
            
            # 3. 初始化手势检测器 - 使用超时机制
            gesture_logger.log_system_event("主系统", "初始化手势检测器")
            if self.config.get('use_improved_detector', False):
                # 使用改进版手势检测器
                success, gesture_detector, error = self._initialize_module_with_timeout(
                    "改进版手势检测器",
                    lambda: ImprovedGestureDetector(camera_index=self.config['camera_index']),
                    timeout=15.0
                )
            else:
                # 使用标准手势检测器
                success, gesture_detector, error = self._initialize_module_with_timeout(
                    "手势检测器",
                    lambda: ImprovedGestureDetector(camera_index=self.config['camera_index']),
                    timeout=15.0
                )
            
            if success:
                self.gesture_detector = gesture_detector
            else:
                gesture_logger.log_error("主系统", f"手势检测器初始化失败: {error}")
                # 尝试使用默认摄像头索引
                try:
                    gesture_logger.log_system_event("主系统", "尝试使用默认摄像头索引")
                    success2, gesture_detector2, error2 = self._initialize_module_with_timeout(
                        "手势检测器(默认摄像头)",
                        lambda: ImprovedGestureDetector(camera_index=0),
                        timeout=10.0
                    )
                    if success2:
                        self.gesture_detector = gesture_detector2
                    else:
                        gesture_logger.log_error("主系统", f"使用默认摄像头也失败: {error2}")
                        self.gesture_detector = None
                except Exception as e2:
                    gesture_logger.log_error("主系统", f"使用默认摄像头异常: {str(e2)}")
                    self.gesture_detector = None
                
                if not self.gesture_detector:
                    gesture_logger.log_system_event("主系统", "手势检测器初始化失败，系统将在无手势检测模式下运行")
            
            # 4. 初始化Web管理后台 - 使用超时机制
            gesture_logger.log_system_event("主系统", "初始化Web管理后台")
            success, web_admin, error = self._initialize_module_with_timeout(
                "Web管理后台",
                lambda: WebAdmin(
                    content_manager=self.content_manager,
                    host=self.config['web_host'],
                    port=self.config['web_port']
                ),
                timeout=10.0
            )
            
            if success:
                self.web_admin = web_admin
            else:
                gesture_logger.log_error("主系统", f"Web管理后台初始化失败: {error}")
                # Web管理后台初始化失败，但不影响其他模块运行
                self.web_admin = None
            
            # 设置模块间连接
            self._setup_module_connections()
            
            gesture_logger.log_system_event("主系统", "所有模块初始化完成")
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"模块初始化失败: {str(e)}")
            # 清理已初始化的模块
            self._cleanup_modules()
            raise
    
    def _setup_module_connections(self):
        """设置模块间连接"""
        try:
            # 手势检测器 -> 显示界面（如果手势检测器可用）
            if self.gesture_detector:
                self.gesture_detector.set_gesture_callback('thumbs_up', self._on_ok_gesture)
                self.gesture_detector.set_gesture_callback('ok', self._on_thumbs_up_gesture)
                gesture_logger.log_system_event("主系统", "手势检测器连接设置完成")
            else:
                gesture_logger.log_system_event("主系统", "手势检测器不可用，跳过连接设置")
            
            # 内容管理器 -> 显示界面
            if self.content_manager:
                self.content_manager.set_content_update_callback(self._on_content_updated)
            
            # 更新显示界面的手势图标
            if self.display_interface:
                self._update_display_gesture_icons()
            
            gesture_logger.log_system_event("主系统", "模块连接设置完成")
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"设置模块连接失败: {str(e)}")
            raise
    
    def _cleanup_modules(self):
        """清理已初始化的模块"""
        try:
            if self.content_manager:
                self.content_manager.stop_file_monitoring()
                self.content_manager = None
            
            if self.display_interface:
                self.display_interface.stop_display()
                self.display_interface = None
            
            if self.gesture_detector:
                self.gesture_detector.stop_detection()
                self.gesture_detector = None
            
            if self.web_admin:
                self.web_admin = None
                
            gesture_logger.log_system_event("主系统", "模块清理完成")
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"模块清理异常: {str(e)}")
    
    def _on_thumbs_up_gesture(self, gesture_data=None):
        """点赞手势回调 - 显示点赞手势图标"""
        try:
            gesture_logger.log_gesture_detected("点赞手势")
            if self.display_interface:
                # 支持基于位置的显示
                hand_position = None
                if gesture_data and 'position' in gesture_data:
                    hand_position = gesture_data['position']
                
                self.display_interface.show_gesture_icon('thumbs_up', hand_position)
            if self.web_admin:
                self.web_admin.record_gesture_event('thumbs_up')
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"处理点赞手势异常: {str(e)}")
    
    def _on_ok_gesture(self, gesture_data=None):
        """OK手势回调 - 显示OK手势图标"""
        try:
            gesture_logger.log_gesture_detected("OK手势")
            if self.display_interface:
                # 支持基于位置的显示
                hand_position = None
                if gesture_data and 'position' in gesture_data:
                    hand_position = gesture_data['position']
                
                self.display_interface.show_gesture_icon('ok', hand_position)
            if self.web_admin:
                self.web_admin.record_gesture_event('ok')
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"处理OK手势异常: {str(e)}")
    
    def _on_content_updated(self):
        """内容更新回调"""
        try:
            gesture_logger.log_system_event("主系统", "内容已更新，刷新显示界面")
            self._update_display_content()
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"处理内容更新异常: {str(e)}")
    
    def _update_display_gesture_icons(self):
        """更新显示界面的手势图标"""
        try:
            if not self.content_manager or not self.display_interface:
                return
                
            # 获取手势图标
            thumbs_up_icon = self.content_manager.get_gesture_icon('thumbs_up')
            ok_icon = self.content_manager.get_gesture_icon('ok')
            
            if thumbs_up_icon and ok_icon:
                gesture_icons = {
                    'thumbs_up': thumbs_up_icon,
                    'ok': ok_icon
                }
                
                self.display_interface.update_content({
                    'gesture_icons': gesture_icons
                })
                
                gesture_logger.log_system_event("主系统", "手势图标已更新")
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"更新手势图标异常: {str(e)}")
    
    def _update_display_content(self):
        """更新显示内容"""
        try:
            if not self.content_manager or not self.display_interface:
                return
                
            # 获取所有内容
            images = self.content_manager.get_content('images')
            texts = self.content_manager.get_content('texts')
            
            # 更新显示界面
            content_data = {
                'gesture_icons': {
                    'thumbs_up': self.content_manager.get_gesture_icon('thumbs_up'),
                    'ok': self.content_manager.get_gesture_icon('ok')
                }
            }
            
            # 如果有图片，立即显示图片内容
            if images:
                # 获取images文件夹路径
                images_dir = self.content_manager.images_dir
                gesture_logger.log_system_event("主系统", f"设置显示图片文件夹: {images_dir}")
                
                # 预加载图片列表（性能优化）
                try:
                    image_files = [os.path.join(images_dir, f) for f in os.listdir(images_dir) 
                                 if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.gif'))]
                    if image_files:
                        self.display_interface.preload_images(image_files)
                        gesture_logger.log_system_event("主系统", f"开始预加载 {len(image_files)} 张图片")
                except Exception as e:
                    gesture_logger.log_error("主系统", f"预加载图片异常: {str(e)}")
                
                # 直接显示images文件夹中的图片
                self.display_interface.show_content(images_dir, 'image')
                gesture_logger.log_system_event("主系统", "已设置显示images文件夹中的图片")
            else:
                gesture_logger.log_system_event("主系统", "没有找到图片内容")
            
            self.display_interface.update_content(content_data)
            
            gesture_logger.log_system_event("主系统", "显示内容已更新")
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"更新显示内容异常: {str(e)}")
    
    def _start_all_modules(self):
        """启动所有模块"""
        try:
            gesture_logger.log_system_event("主系统", "开始启动所有模块")
            
            # 1. 启动显示界面
            if self.display_interface:
                gesture_logger.log_system_event("主系统", "启动显示界面")
                self.display_interface.start_display()
                
                # 启动后立即更新显示内容（显示images文件夹中的图片）
                gesture_logger.log_system_event("主系统", "更新显示内容")
                self._update_display_content()
                
                if self.web_admin:
                    self.web_admin.update_system_status('display_interface', True)
            else:
                gesture_logger.log_system_event("主系统", "显示界面不可用，跳过启动")
                if self.web_admin:
                    self.web_admin.update_system_status('display_interface', False)
            
            # 2. 启动手势检测 - 添加错误处理
            if self.gesture_detector:
                gesture_logger.log_system_event("主系统", "启动手势检测")
                try:
                    self.gesture_detector.start_detection()
                    if self.web_admin:
                        self.web_admin.update_system_status('gesture_detector', True)
                    gesture_logger.log_system_event("主系统", "手势检测启动成功")
                except Exception as e:
                    gesture_logger.log_error("主系统", f"手势检测启动失败: {str(e)}")
                    if self.web_admin:
                        self.web_admin.update_system_status('gesture_detector', False)
                    # 手势检测失败不影响其他模块运行
            else:
                gesture_logger.log_system_event("主系统", "手势检测器不可用，跳过启动")
                if self.web_admin:
                    self.web_admin.update_system_status('gesture_detector', False)
            
            # 3. 启动Web管理后台
            if self.web_admin:
                gesture_logger.log_system_event("主系统", "启动Web管理后台")
                self.web_admin.start_server_thread()
                self.web_admin.update_system_status('content_manager', True)
            else:
                gesture_logger.log_system_event("主系统", "Web管理后台不可用，跳过启动")
            
            # 启动性能监控
            gesture_logger.log_system_event("主系统", "启动性能监控")
            performance_monitor.start_monitoring()
            
            gesture_logger.log_system_event("主系统", "所有模块启动完成")
            if self.web_admin:
                gesture_logger.log_system_event("主系统", f"Web管理后台地址: http://{self.config['web_host']}:{self.config['web_port']}")
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"启动模块失败: {str(e)}")
            raise
    
    def _monitor_system(self):
        """系统监控循环"""
        gesture_logger.log_system_event("主系统", "开始系统监控")
        
        while not self.shutdown_event.is_set():
            try:
                # 检查各模块状态
                if self.gesture_detector and not self.gesture_detector.is_running:
                    gesture_logger.log_error("主系统", "手势检测器异常停止")
                    if self.web_admin:
                        self.web_admin.update_system_status('gesture_detector', False)
                
                if self.display_interface and not self.display_interface.is_running:
                    gesture_logger.log_error("主系统", "显示界面异常停止")
                    if self.web_admin:
                        self.web_admin.update_system_status('display_interface', False)
                
                # 等待一段时间
                self.shutdown_event.wait(5.0)
                
            except Exception as e:
                gesture_logger.log_error("主系统", f"系统监控异常: {str(e)}")
                time.sleep(1)
        
        gesture_logger.log_system_event("主系统", "系统监控结束")
    
    def start(self):
        """启动系统"""
        try:
            gesture_logger.log_system_event("主系统", "开始启动手势识别布告栏系统")
            
            # 设置信号处理
            self._setup_signal_handlers()
            
            # 初始化模块
            self._initialize_modules()
            
            # 启动所有模块
            self._start_all_modules()
            
            self.is_running = True
            
            # 启动系统监控
            monitor_thread = threading.Thread(target=self._monitor_system, daemon=True)
            monitor_thread.start()
            
            # 启动4K优化器
            tv_4k_optimizer.start_optimization()
            
            gesture_logger.log_system_event("主系统", "系统启动完成，开始运行")
            
            # 启动后显示图片文件夹内容
            if self.display_interface:
                images_folder = "content/images"
                if os.path.exists(images_folder):
                    self.display_interface.show_content(images_folder, 'image')
                    gesture_logger.log_system_event("主系统", f"启动后显示图片文件夹: {images_folder}")
                else:
                    gesture_logger.log_system_event("主系统", f"图片文件夹不存在: {images_folder}")
            
            # 主循环 - 包含显示更新
            try:
                gesture_logger.log_system_event("主系统", "系统运行中，按Ctrl+C退出")
                while self.is_running and not self.shutdown_event.is_set():
                    # 检查窗口是否被关闭
                    if self.display_interface and self.display_interface.is_window_closed():
                        gesture_logger.log_system_event("主系统", "检测到窗口被关闭，停止系统")
                        break
                    
                    # 更新显示界面（如果存在）
                    if self.display_interface and self.display_interface.is_display_active():
                        if not self.display_interface.update_display():
                            # 显示界面退出，停止系统
                            gesture_logger.log_system_event("主系统", "显示界面退出，停止系统")
                            break
                    
                    # 短暂等待，避免CPU占用过高
                    time.sleep(0.01)
            except KeyboardInterrupt:
                gesture_logger.log_system_event("主系统", "接收到键盘中断信号")
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"系统启动失败: {str(e)}")
            raise
        finally:
            self.shutdown()
    
    def shutdown(self):
        """关闭系统"""
        try:
            if not self.is_running:
                return
            
            gesture_logger.log_system_event("主系统", "开始关闭系统")
            self.is_running = False
            self.shutdown_event.set()
            
            # 停止所有模块
            if self.gesture_detector:
                gesture_logger.log_system_event("主系统", "停止手势检测器")
                try:
                    self.gesture_detector.stop_detection()
                except Exception as e:
                    gesture_logger.log_error("主系统", f"停止手势检测器异常: {str(e)}")
                if self.web_admin:
                    self.web_admin.update_system_status('gesture_detector', False)
            
            if self.display_interface:
                gesture_logger.log_system_event("主系统", "停止显示界面")
                self.display_interface.stop_display()
                if self.web_admin:
                    self.web_admin.update_system_status('display_interface', False)
            
            if self.content_manager:
                gesture_logger.log_system_event("主系统", "停止内容管理器")
                self.content_manager.stop_file_monitoring()
                if self.web_admin:
                    self.web_admin.update_system_status('content_manager', False)
            
            # 停止4K优化器
            tv_4k_optimizer.stop_optimization()
            
            # 停止性能监控
            gesture_logger.log_system_event("主系统", "停止性能监控")
            performance_monitor.stop_monitoring()
            
            gesture_logger.log_system_event("主系统", "系统关闭完成")
            
        except Exception as e:
            gesture_logger.log_error("主系统", f"系统关闭异常: {str(e)}")


def main():
    """主函数"""
    try:
        # 检查Python版本
        if sys.version_info < (3, 8):
            print("错误: 需要Python 3.8或更高版本")
            sys.exit(1)
        
        # 创建系统实例
        system = GestureSystem()
        
        # 启动系统
        system.start()
        
    except KeyboardInterrupt:
        print("\n系统被用户中断")
    except Exception as e:
        print(f"系统运行异常: {str(e)}")
        gesture_logger.log_error("主系统", f"系统运行异常: {str(e)}")
    finally:
        print("系统已退出")


if __name__ == "__main__":
    main()