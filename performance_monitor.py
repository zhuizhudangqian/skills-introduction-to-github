"""
性能监控模块
监控系统性能，包括内存使用、CPU使用率、帧率等
"""

import time
import threading
import psutil
import os
from typing import Dict, Optional
from logger_config import gesture_logger


class PerformanceMonitor:
    """性能监控器"""
    
    def __init__(self, monitor_interval: float = 30.0):
        """
        初始化性能监控器
        
        Args:
            monitor_interval (float): 监控间隔（秒）
        """
        self.monitor_interval = monitor_interval
        self.is_monitoring = False
        self.monitor_thread = None
        
        # 性能数据
        self.performance_data = {
            'cpu_percent': 0.0,
            'memory_percent': 0.0,
            'memory_used_mb': 0.0,
            'memory_available_mb': 0.0,
            'disk_usage_percent': 0.0,
            'frame_rate': 0.0,
            'last_update': 0.0
        }
        
        # 帧率监控
        self.frame_times = []
        self.max_frame_samples = 30  # 保留最近30帧的时间
        
        gesture_logger.log_system_event("性能监控", "初始化完成")
    
    def start_monitoring(self):
        """开始性能监控"""
        try:
            if self.is_monitoring:
                gesture_logger.log_system_event("性能监控", "监控已在进行中")
                return
            
            self.is_monitoring = True
            self.monitor_thread = threading.Thread(target=self._monitor_worker, daemon=True)
            self.monitor_thread.start()
            
            gesture_logger.log_system_event("性能监控", f"开始性能监控，间隔: {self.monitor_interval}秒")
            
        except Exception as e:
            gesture_logger.log_error("性能监控", f"启动监控异常: {str(e)}")
            self.is_monitoring = False
    
    def stop_monitoring(self):
        """停止性能监控"""
        try:
            self.is_monitoring = False
            if self.monitor_thread and self.monitor_thread.is_alive():
                self.monitor_thread.join(timeout=5)
            
            gesture_logger.log_system_event("性能监控", "性能监控已停止")
            
        except Exception as e:
            gesture_logger.log_error("性能监控", f"停止监控异常: {str(e)}")
    
    def _monitor_worker(self):
        """监控工作线程"""
        try:
            while self.is_monitoring:
                try:
                    # 更新性能数据
                    self._update_performance_data()
                    
                    # 检查性能警告
                    self._check_performance_warnings()
                    
                    # 等待下次监控
                    time.sleep(self.monitor_interval)
                    
                except Exception as e:
                    gesture_logger.log_error("性能监控", f"监控工作线程异常: {str(e)}")
                    time.sleep(self.monitor_interval)
            
        except Exception as e:
            gesture_logger.log_error("性能监控", f"监控工作线程异常: {str(e)}")
    
    def _update_performance_data(self):
        """更新性能数据"""
        try:
            # CPU使用率
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # 内存使用情况
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_used_mb = memory.used / (1024 * 1024)
            memory_available_mb = memory.available / (1024 * 1024)
            
            # 磁盘使用情况
            disk = psutil.disk_usage('/')
            disk_usage_percent = disk.percent
            
            # 计算帧率
            frame_rate = self._calculate_frame_rate()
            
            # 更新数据
            self.performance_data.update({
                'cpu_percent': cpu_percent,
                'memory_percent': memory_percent,
                'memory_used_mb': memory_used_mb,
                'memory_available_mb': memory_available_mb,
                'disk_usage_percent': disk_usage_percent,
                'frame_rate': frame_rate,
                'last_update': time.time()
            })
            
        except Exception as e:
            gesture_logger.log_error("性能监控", f"更新性能数据异常: {str(e)}")
    
    def _calculate_frame_rate(self) -> float:
        """计算帧率"""
        try:
            if len(self.frame_times) < 2:
                return 0.0
            
            # 计算最近帧的平均间隔
            recent_times = self.frame_times[-10:]  # 最近10帧
            if len(recent_times) < 2:
                return 0.0
            
            intervals = [recent_times[i] - recent_times[i-1] for i in range(1, len(recent_times))]
            avg_interval = sum(intervals) / len(intervals)
            
            if avg_interval > 0:
                return 1.0 / avg_interval
            else:
                return 0.0
                
        except Exception as e:
            gesture_logger.log_error("性能监控", f"计算帧率异常: {str(e)}")
            return 0.0
    
    def record_frame(self):
        """记录帧时间"""
        try:
            current_time = time.time()
            self.frame_times.append(current_time)
            
            # 保持最近N帧的时间
            if len(self.frame_times) > self.max_frame_samples:
                self.frame_times.pop(0)
                
        except Exception as e:
            gesture_logger.log_error("性能监控", f"记录帧时间异常: {str(e)}")
    
    def _check_performance_warnings(self):
        """检查性能警告"""
        try:
            # CPU使用率警告
            if self.performance_data['cpu_percent'] > 80:
                gesture_logger.log_system_event("性能监控", f"CPU使用率过高: {self.performance_data['cpu_percent']:.1f}%")
            
            # 内存使用率警告
            if self.performance_data['memory_percent'] > 85:
                gesture_logger.log_system_event("性能监控", f"内存使用率过高: {self.performance_data['memory_percent']:.1f}%")
            
            # 磁盘使用率警告
            if self.performance_data['disk_usage_percent'] > 90:
                gesture_logger.log_system_event("性能监控", f"磁盘使用率过高: {self.performance_data['disk_usage_percent']:.1f}%")
            
            # 帧率警告
            if self.performance_data['frame_rate'] > 0 and self.performance_data['frame_rate'] < 15:
                gesture_logger.log_system_event("性能监控", f"帧率过低: {self.performance_data['frame_rate']:.1f} FPS")
                
        except Exception as e:
            gesture_logger.log_error("性能监控", f"检查性能警告异常: {str(e)}")
    
    def get_performance_data(self) -> Dict[str, float]:
        """获取性能数据"""
        try:
            return self.performance_data.copy()
        except Exception as e:
            gesture_logger.log_error("性能监控", f"获取性能数据异常: {str(e)}")
            return {}
    
    def get_performance_summary(self) -> str:
        """获取性能摘要"""
        try:
            data = self.performance_data
            summary = f"""
性能监控摘要:
- CPU使用率: {data['cpu_percent']:.1f}%
- 内存使用率: {data['memory_percent']:.1f}% ({data['memory_used_mb']:.1f}MB / {data['memory_available_mb']:.1f}MB可用)
- 磁盘使用率: {data['disk_usage_percent']:.1f}%
- 帧率: {data['frame_rate']:.1f} FPS
- 最后更新: {time.strftime('%H:%M:%S', time.localtime(data['last_update']))}
            """.strip()
            
            return summary
            
        except Exception as e:
            gesture_logger.log_error("性能监控", f"获取性能摘要异常: {str(e)}")
            return "性能数据不可用"
    
    def is_high_performance_mode(self) -> bool:
        """判断是否为高性能模式"""
        try:
            # 如果CPU使用率低、内存充足、帧率高，则认为是高性能模式
            return (self.performance_data['cpu_percent'] < 50 and 
                   self.performance_data['memory_percent'] < 70 and 
                   self.performance_data['frame_rate'] > 25)
        except:
            return False
    
    def is_low_performance_mode(self) -> bool:
        """判断是否为低性能模式"""
        try:
            # 如果CPU使用率高、内存不足、帧率低，则认为是低性能模式
            return (self.performance_data['cpu_percent'] > 80 or 
                   self.performance_data['memory_percent'] > 85 or 
                   (self.performance_data['frame_rate'] > 0 and self.performance_data['frame_rate'] < 15))
        except:
            return False


# 全局性能监控实例
performance_monitor = PerformanceMonitor()
