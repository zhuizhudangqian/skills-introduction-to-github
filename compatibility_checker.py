"""
设备兼容性检查工具
自动检测设备能力并调整配置参数
"""

import os
import sys
import platform
import psutil
import cv2
import numpy as np
from typing import Dict, Any, Tuple
from logger_config import gesture_logger


class CompatibilityChecker:
    """设备兼容性检查器"""
    
    def __init__(self):
        """初始化检查器"""
        self.system_info = {}
        self.recommendations = []
        self.warnings = []
        self.errors = []
        
        gesture_logger.log_system_event("兼容性检查器", "初始化完成")
    
    def check_system_compatibility(self) -> Dict[str, Any]:
        """
        检查系统兼容性
        
        Returns:
            兼容性报告
        """
        try:
            gesture_logger.log_system_event("兼容性检查器", "开始系统兼容性检查")
            
            # 检查操作系统
            os_info = self._check_operating_system()
            
            # 检查硬件配置
            hardware_info = self._check_hardware()
            
            # 检查Python环境
            python_info = self._check_python_environment()
            
            # 检查依赖包
            dependencies_info = self._check_dependencies()
            
            # 检查摄像头
            camera_info = self._check_camera()
            
            # 检查显示设备
            display_info = self._check_display()
            
            # 生成兼容性报告
            compatibility_report = {
                'system': os_info,
                'hardware': hardware_info,
                'python': python_info,
                'dependencies': dependencies_info,
                'camera': camera_info,
                'display': display_info,
                'recommendations': self.recommendations,
                'warnings': self.warnings,
                'errors': self.errors,
                'compatibility_score': self._calculate_compatibility_score()
            }
            
            gesture_logger.log_system_event("兼容性检查器", 
                f"兼容性检查完成，得分: {compatibility_report['compatibility_score']}/100")
            
            return compatibility_report
            
        except Exception as e:
            gesture_logger.log_error("兼容性检查器", f"兼容性检查异常: {str(e)}")
            return {'error': str(e)}
    
    def _check_operating_system(self) -> Dict[str, Any]:
        """检查操作系统"""
        try:
            os_name = platform.system()
            os_version = platform.version()
            os_arch = platform.architecture()[0]
            
            info = {
                'name': os_name,
                'version': os_version,
                'architecture': os_arch,
                'compatible': True
            }
            
            # 检查操作系统兼容性
            if os_name not in ['Windows', 'Linux', 'Darwin']:
                self.warnings.append(f"未测试的操作系统: {os_name}")
                info['compatible'] = False
            
            gesture_logger.log_system_event("兼容性检查器", 
                f"操作系统: {os_name} {os_version} ({os_arch})")
            
            return info
            
        except Exception as e:
            gesture_logger.log_error("兼容性检查器", f"操作系统检查异常: {str(e)}")
            return {'error': str(e)}
    
    def _check_hardware(self) -> Dict[str, Any]:
        """检查硬件配置"""
        try:
            # 内存信息
            memory = psutil.virtual_memory()
            memory_gb = memory.total / (1024**3)
            
            # CPU信息
            cpu_count = psutil.cpu_count()
            cpu_freq = psutil.cpu_freq()
            
            # 磁盘信息
            disk = psutil.disk_usage('/')
            disk_gb = disk.free / (1024**3)
            
            info = {
                'memory': {
                    'total_gb': round(memory_gb, 2),
                    'available_gb': round(memory.available / (1024**3), 2),
                    'sufficient': memory_gb >= 8  # 至少8GB
                },
                'cpu': {
                    'cores': cpu_count,
                    'frequency_mhz': round(cpu_freq.current, 2) if cpu_freq else 'Unknown',
                    'sufficient': cpu_count >= 4  # 至少4核
                },
                'disk': {
                    'free_gb': round(disk_gb, 2),
                    'sufficient': disk_gb >= 10  # 至少10GB
                }
            }
            
            # 检查内存
            if memory_gb < 8:
                self.warnings.append(f"内存不足: {memory_gb:.1f}GB (推荐8GB+)")
            elif memory_gb < 16:
                self.recommendations.append(f"内存: {memory_gb:.1f}GB (推荐16GB+用于4K显示)")
            
            # 检查CPU
            if cpu_count < 4:
                self.warnings.append(f"CPU核心数不足: {cpu_count}核 (推荐4核+)")
            
            # 检查磁盘空间
            if disk_gb < 10:
                self.warnings.append(f"磁盘空间不足: {disk_gb:.1f}GB (推荐10GB+)")
            
            gesture_logger.log_system_event("兼容性检查器", 
                f"硬件: {memory_gb:.1f}GB内存, {cpu_count}核CPU, {disk_gb:.1f}GB磁盘")
            
            return info
            
        except Exception as e:
            gesture_logger.log_error("兼容性检查器", f"硬件检查异常: {str(e)}")
            return {'error': str(e)}
    
    def _check_python_environment(self) -> Dict[str, Any]:
        """检查Python环境"""
        try:
            python_version = sys.version_info
            python_path = sys.executable
            
            info = {
                'version': f"{python_version.major}.{python_version.minor}.{python_version.micro}",
                'path': python_path,
                'compatible': python_version >= (3, 8)
            }
            
            # 检查Python版本
            if python_version < (3, 8):
                self.errors.append(f"Python版本过低: {info['version']} (需要3.8+)")
                info['compatible'] = False
            elif python_version < (3, 9):
                self.warnings.append(f"Python版本: {info['version']} (推荐3.9+)")
            
            gesture_logger.log_system_event("兼容性检查器", 
                f"Python版本: {info['version']}")
            
            return info
            
        except Exception as e:
            gesture_logger.log_error("兼容性检查器", f"Python环境检查异常: {str(e)}")
            return {'error': str(e)}
    
    def _check_dependencies(self) -> Dict[str, Any]:
        """检查依赖包"""
        try:
            dependencies = {
                'opencv-python': False,
                'numpy': False,
                'pillow': False,
                'psutil': False,
                'flask': False
            }
            
            # 检查OpenCV
            try:
                import cv2
                dependencies['opencv-python'] = True
                cv2_version = cv2.__version__
            except ImportError:
                self.errors.append("缺少OpenCV包 (opencv-python)")
            
            # 检查NumPy
            try:
                import numpy
                dependencies['numpy'] = True
                numpy_version = numpy.__version__
            except ImportError:
                self.errors.append("缺少NumPy包 (numpy)")
            
            # 检查Pillow
            try:
                import PIL
                dependencies['pillow'] = True
                pil_version = PIL.__version__
            except ImportError:
                self.errors.append("缺少Pillow包 (pillow)")
            
            # 检查psutil
            try:
                import psutil
                dependencies['psutil'] = True
            except ImportError:
                self.errors.append("缺少psutil包")
            
            # 检查Flask
            try:
                import flask
                dependencies['flask'] = True
            except ImportError:
                self.errors.append("缺少Flask包")
            
            info = {
                'dependencies': dependencies,
                'all_installed': all(dependencies.values()),
                'missing': [k for k, v in dependencies.items() if not v]
            }
            
            gesture_logger.log_system_event("兼容性检查器", 
                f"依赖包检查: {sum(dependencies.values())}/{len(dependencies)} 已安装")
            
            return info
            
        except Exception as e:
            gesture_logger.log_error("兼容性检查器", f"依赖包检查异常: {str(e)}")
            return {'error': str(e)}
    
    def _check_camera(self) -> Dict[str, Any]:
        """检查摄像头"""
        try:
            camera_available = False
            camera_count = 0
            
            # 尝试检测摄像头
            for i in range(5):  # 检查前5个摄像头索引
                try:
                    cap = cv2.VideoCapture(i)
                    if cap.isOpened():
                        camera_count += 1
                        cap.release()
                except:
                    continue
            
            if camera_count > 0:
                camera_available = True
            else:
                self.warnings.append("未检测到可用摄像头")
            
            info = {
                'available': camera_available,
                'count': camera_count,
                'compatible': camera_available
            }
            
            gesture_logger.log_system_event("兼容性检查器", 
                f"摄像头: {'可用' if camera_available else '不可用'} ({camera_count}个)")
            
            return info
            
        except Exception as e:
            gesture_logger.log_error("兼容性检查器", f"摄像头检查异常: {str(e)}")
            return {'error': str(e)}
    
    def _check_display(self) -> Dict[str, Any]:
        """检查显示设备"""
        try:
            # 获取屏幕分辨率
            try:
                import tkinter as tk
                root = tk.Tk()
                screen_width = root.winfo_screenwidth()
                screen_height = root.winfo_screenheight()
                root.destroy()
            except:
                screen_width = 1920
                screen_height = 1080
            
            # 判断显示能力
            is_4k = screen_width >= 3840 and screen_height >= 2160
            is_hd = screen_width >= 1920 and screen_height >= 1080
            
            info = {
                'width': screen_width,
                'height': screen_height,
                'is_4k': is_4k,
                'is_hd': is_hd,
                'resolution_support': '4K' if is_4k else 'HD' if is_hd else 'SD'
            }
            
            # 根据分辨率给出建议
            if not is_4k:
                if is_hd:
                    self.recommendations.append(f"当前分辨率: {screen_width}x{screen_height} (推荐4K: 3840x2160)")
                else:
                    self.warnings.append(f"分辨率较低: {screen_width}x{screen_height} (推荐1920x1080+)")
            
            gesture_logger.log_system_event("兼容性检查器", 
                f"显示分辨率: {screen_width}x{screen_height} ({info['resolution_support']})")
            
            return info
            
        except Exception as e:
            gesture_logger.log_error("兼容性检查器", f"显示设备检查异常: {str(e)}")
            return {'error': str(e)}
    
    def _calculate_compatibility_score(self) -> int:
        """计算兼容性得分"""
        try:
            score = 100
            
            # 根据错误扣分
            score -= len(self.errors) * 20
            
            # 根据警告扣分
            score -= len(self.warnings) * 5
            
            # 根据建议扣分
            score -= len(self.recommendations) * 2
            
            return max(0, score)
            
        except Exception as e:
            gesture_logger.log_error("兼容性检查器", f"兼容性得分计算异常: {str(e)}")
            return 0
    
    def generate_adaptive_config(self, compatibility_report: Dict[str, Any]) -> Dict[str, Any]:
        """
        根据兼容性报告生成自适应配置
        
        Args:
            compatibility_report: 兼容性报告
            
        Returns:
            自适应配置
        """
        try:
            gesture_logger.log_system_event("兼容性检查器", "生成自适应配置")
            
            # 基础配置
            config = {
                'camera': {
                    'index': 0,
                    'width': 640,
                    'height': 480,
                    'fps': 30
                },
                'display': {
                    'width': 1920,  # 默认HD
                    'height': 1080,
                    'fullscreen': True,
                    'fps': 30,
                    'tv_optimization': False,
                    'large_screen': False,
                    'viewing_distance': 1.5,
                    'icon_scale_factor': 1.0,
                    'text_scale_factor': 1.0,
                    'gesture_icon_size': 80,
                    'max_image_size': 10 * 1024 * 1024,  # 10MB
                    'image_quality': 'medium',
                    'smooth_scaling': True
                },
                'content': {
                    'max_file_size': 10 * 1024 * 1024,  # 10MB
                    'image_cache_size': 2,
                    'memory_cleanup_interval': 300,
                    'preload_images': False,
                    'image_compression': 75,
                    '4k_optimization': False,
                    'large_screen_support': False
                }
            }
            
            # 根据硬件调整配置
            hardware = compatibility_report.get('hardware', {})
            memory_gb = hardware.get('memory', {}).get('total_gb', 8)
            cpu_cores = hardware.get('cpu', {}).get('cores', 4)
            
            # 根据内存调整
            if memory_gb >= 32:
                config['content']['image_cache_size'] = 5
                config['content']['preload_images'] = True
                config['content']['max_file_size'] = 100 * 1024 * 1024  # 100MB
            elif memory_gb >= 16:
                config['content']['image_cache_size'] = 3
                config['content']['preload_images'] = True
                config['content']['max_file_size'] = 50 * 1024 * 1024  # 50MB
            elif memory_gb >= 8:
                config['content']['image_cache_size'] = 2
                config['content']['preload_images'] = False
                config['content']['max_file_size'] = 20 * 1024 * 1024  # 20MB
            else:
                config['content']['image_cache_size'] = 1
                config['content']['preload_images'] = False
                config['content']['max_file_size'] = 10 * 1024 * 1024  # 10MB
            
            # 根据显示设备调整配置
            display = compatibility_report.get('display', {})
            screen_width = display.get('width', 1920)
            screen_height = display.get('height', 1080)
            
            config['display']['width'] = screen_width
            config['display']['height'] = screen_height
            
            # 4K支持
            if screen_width >= 3840 and screen_height >= 2160:
                config['display']['tv_optimization'] = True
                config['display']['large_screen'] = True
                config['display']['viewing_distance'] = 3.0
                config['display']['icon_scale_factor'] = 2.5
                config['display']['text_scale_factor'] = 2.0
                config['display']['gesture_icon_size'] = 200
                config['display']['max_image_size'] = 50 * 1024 * 1024
                config['display']['image_quality'] = 'high'
                config['content']['4k_optimization'] = True
                config['content']['large_screen_support'] = True
                config['content']['max_file_size'] = 50 * 1024 * 1024
            elif screen_width >= 1920 and screen_height >= 1080:
                config['display']['tv_optimization'] = False
                config['display']['large_screen'] = True
                config['display']['viewing_distance'] = 2.0
                config['display']['icon_scale_factor'] = 1.5
                config['display']['text_scale_factor'] = 1.2
                config['display']['gesture_icon_size'] = 120
                config['display']['max_image_size'] = 20 * 1024 * 1024
                config['display']['image_quality'] = 'medium'
                config['content']['4k_optimization'] = False
                config['content']['large_screen_support'] = True
                config['content']['max_file_size'] = 20 * 1024 * 1024
            else:
                config['display']['tv_optimization'] = False
                config['display']['large_screen'] = False
                config['display']['viewing_distance'] = 1.0
                config['display']['icon_scale_factor'] = 1.0
                config['display']['text_scale_factor'] = 1.0
                config['display']['gesture_icon_size'] = 80
                config['display']['max_image_size'] = 10 * 1024 * 1024
                config['display']['image_quality'] = 'medium'
                config['content']['4k_optimization'] = False
                config['content']['large_screen_support'] = False
                config['content']['max_file_size'] = 10 * 1024 * 1024
            
            # 根据CPU调整
            if cpu_cores >= 8:
                config['content']['memory_cleanup_interval'] = 600  # 10分钟
            elif cpu_cores >= 4:
                config['content']['memory_cleanup_interval'] = 300  # 5分钟
            else:
                config['content']['memory_cleanup_interval'] = 180  # 3分钟
            
            gesture_logger.log_system_event("兼容性检查器", 
                f"自适应配置生成完成: {screen_width}x{screen_height}, {memory_gb:.1f}GB内存")
            
            return config
            
        except Exception as e:
            gesture_logger.log_error("兼容性检查器", f"自适应配置生成异常: {str(e)}")
            return {}
    
    def print_compatibility_report(self, report: Dict[str, Any]):
        """打印兼容性报告"""
        try:
            print("\n" + "="*60)
            print("🔍 设备兼容性检查报告")
            print("="*60)
            
            # 系统信息
            system = report.get('system', {})
            print(f"🖥️  操作系统: {system.get('name', 'Unknown')} {system.get('version', '')}")
            print(f"📱 架构: {system.get('architecture', 'Unknown')}")
            
            # 硬件信息
            hardware = report.get('hardware', {})
            memory = hardware.get('memory', {})
            cpu = hardware.get('cpu', {})
            disk = hardware.get('disk', {})
            
            print(f"💾 内存: {memory.get('total_gb', 0):.1f}GB (可用: {memory.get('available_gb', 0):.1f}GB)")
            print(f"🔧 CPU: {cpu.get('cores', 0)}核 {cpu.get('frequency_mhz', 0)}MHz")
            print(f"💿 磁盘: {disk.get('free_gb', 0):.1f}GB 可用")
            
            # Python环境
            python = report.get('python', {})
            print(f"🐍 Python: {python.get('version', 'Unknown')}")
            
            # 依赖包
            dependencies = report.get('dependencies', {})
            deps = dependencies.get('dependencies', {})
            installed = sum(deps.values())
            total = len(deps)
            print(f"📦 依赖包: {installed}/{total} 已安装")
            
            # 摄像头
            camera = report.get('camera', {})
            print(f"📷 摄像头: {'可用' if camera.get('available', False) else '不可用'} ({camera.get('count', 0)}个)")
            
            # 显示设备
            display = report.get('display', {})
            print(f"🖼️  显示: {display.get('width', 0)}x{display.get('height', 0)} ({display.get('resolution_support', 'Unknown')})")
            
            # 兼容性得分
            score = report.get('compatibility_score', 0)
            print(f"📊 兼容性得分: {score}/100")
            
            # 错误信息
            errors = report.get('errors', [])
            if errors:
                print("\n❌ 错误:")
                for error in errors:
                    print(f"   • {error}")
            
            # 警告信息
            warnings = report.get('warnings', [])
            if warnings:
                print("\n⚠️  警告:")
                for warning in warnings:
                    print(f"   • {warning}")
            
            # 建议信息
            recommendations = report.get('recommendations', [])
            if recommendations:
                print("\n💡 建议:")
                for rec in recommendations:
                    print(f"   • {rec}")
            
            print("="*60)
            
        except Exception as e:
            gesture_logger.log_error("兼容性检查器", f"打印报告异常: {str(e)}")


# 全局兼容性检查器实例
compatibility_checker = CompatibilityChecker()


def main():
    """主函数 - 兼容性检查工具"""
    try:
        print("🔍 开始设备兼容性检查...")
        
        # 执行兼容性检查
        report = compatibility_checker.check_system_compatibility()
        
        # 打印报告
        compatibility_checker.print_compatibility_report(report)
        
        # 生成自适应配置
        adaptive_config = compatibility_checker.generate_adaptive_config(report)
        
        print("\n🔧 自适应配置已生成")
        print("💡 系统将根据设备能力自动调整参数")
        
        return report, adaptive_config
        
    except Exception as e:
        print(f"❌ 兼容性检查失败: {str(e)}")
        return None, None


if __name__ == "__main__":
    main()
