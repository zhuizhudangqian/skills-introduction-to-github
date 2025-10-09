"""
自适应配置系统
根据设备能力自动调整系统参数
"""

import os
import sys
from typing import Dict, Any, Optional
from compatibility_checker import compatibility_checker
from logger_config import gesture_logger


class AdaptiveConfig:
    """自适应配置管理器"""
    
    def __init__(self):
        """初始化自适应配置"""
        self.base_config = {}
        self.adaptive_config = {}
        self.device_capabilities = {}
        
        gesture_logger.log_system_event("自适应配置", "初始化完成")
    
    def load_adaptive_config(self) -> Dict[str, Any]:
        """
        加载自适应配置
        
        Returns:
            自适应配置字典
        """
        try:
            gesture_logger.log_system_event("自适应配置", "开始加载自适应配置")
            
            # 执行兼容性检查
            compatibility_report = compatibility_checker.check_system_compatibility()
            
            # 生成自适应配置
            self.adaptive_config = compatibility_checker.generate_adaptive_config(compatibility_report)
            
            # 保存设备能力信息
            self.device_capabilities = {
                'memory_gb': compatibility_report.get('hardware', {}).get('memory', {}).get('total_gb', 8),
                'cpu_cores': compatibility_report.get('hardware', {}).get('cpu', {}).get('cores', 4),
                'screen_width': compatibility_report.get('display', {}).get('width', 1920),
                'screen_height': compatibility_report.get('display', {}).get('height', 1080),
                'is_4k': compatibility_report.get('display', {}).get('is_4k', False),
                'camera_available': compatibility_report.get('camera', {}).get('available', False),
                'compatibility_score': compatibility_report.get('compatibility_score', 0)
            }
            
            gesture_logger.log_system_event("自适应配置", 
                f"配置加载完成: {self.device_capabilities['screen_width']}x{self.device_capabilities['screen_height']}, "
                f"{self.device_capabilities['memory_gb']:.1f}GB内存")
            
            return self.adaptive_config
            
        except Exception as e:
            gesture_logger.log_error("自适应配置", f"加载自适应配置异常: {str(e)}")
            return self._get_fallback_config()
    
    def _get_fallback_config(self) -> Dict[str, Any]:
        """获取备用配置"""
        return {
            'camera': {
                'index': 0,
                'width': 640,
                'height': 480,
                'fps': 30
            },
            'display': {
                'width': 1920,
                'height': 1080,
                'fullscreen': True,
                'fps': 30,
                'tv_optimization': False,
                'large_screen': False,
                'viewing_distance': 1.5,
                'icon_scale_factor': 1.0,
                'text_scale_factor': 1.0,
                'gesture_icon_size': 80,
                'max_image_size': 10 * 1024 * 1024,
                'image_quality': 'medium',
                'smooth_scaling': True
            },
            'content': {
                'max_file_size': 10 * 1024 * 1024,
                'image_cache_size': 1,
                'memory_cleanup_interval': 180,
                'preload_images': False,
                'image_compression': 75,
                '4k_optimization': False,
                'large_screen_support': False
            }
        }
    
    def get_optimized_config(self) -> Dict[str, Any]:
        """
        获取优化后的配置
        
        Returns:
            优化配置字典
        """
        try:
            if not self.adaptive_config:
                self.adaptive_config = self.load_adaptive_config()
            
            # 根据设备能力进一步优化
            optimized_config = self._optimize_for_device()
            
            gesture_logger.log_system_event("自适应配置", "配置优化完成")
            
            return optimized_config
            
        except Exception as e:
            gesture_logger.log_error("自适应配置", f"配置优化异常: {str(e)}")
            return self.adaptive_config
    
    def _optimize_for_device(self) -> Dict[str, Any]:
        """根据设备能力优化配置"""
        try:
            config = self.adaptive_config.copy()
            capabilities = self.device_capabilities
            
            # 根据兼容性得分调整
            score = capabilities.get('compatibility_score', 0)
            
            if score >= 90:
                # 高性能设备 - 启用所有优化
                config['display']['smooth_scaling'] = True
                config['content']['preload_images'] = True
                config['content']['image_compression'] = 90
            elif score >= 70:
                # 中等性能设备 - 部分优化
                config['display']['smooth_scaling'] = True
                config['content']['preload_images'] = False
                config['content']['image_compression'] = 80
            else:
                # 低性能设备 - 保守设置
                config['display']['smooth_scaling'] = False
                config['content']['preload_images'] = False
                config['content']['image_compression'] = 70
            
            # 根据内存调整缓存
            memory_gb = capabilities.get('memory_gb', 8)
            if memory_gb >= 32:
                config['content']['image_cache_size'] = 5
            elif memory_gb >= 16:
                config['content']['image_cache_size'] = 3
            elif memory_gb >= 8:
                config['content']['image_cache_size'] = 2
            else:
                config['content']['image_cache_size'] = 1
            
            # 根据CPU调整清理间隔
            cpu_cores = capabilities.get('cpu_cores', 4)
            if cpu_cores >= 8:
                config['content']['memory_cleanup_interval'] = 600  # 10分钟
            elif cpu_cores >= 4:
                config['content']['memory_cleanup_interval'] = 300  # 5分钟
            else:
                config['content']['memory_cleanup_interval'] = 180  # 3分钟
            
            return config
            
        except Exception as e:
            gesture_logger.log_error("自适应配置", f"设备优化异常: {str(e)}")
            return self.adaptive_config
    
    def get_device_info(self) -> Dict[str, Any]:
        """获取设备信息"""
        return self.device_capabilities.copy()
    
    def is_4k_capable(self) -> bool:
        """检查是否支持4K"""
        return self.device_capabilities.get('is_4k', False)
    
    def is_high_performance(self) -> bool:
        """检查是否为高性能设备"""
        score = self.device_capabilities.get('compatibility_score', 0)
        memory_gb = self.device_capabilities.get('memory_gb', 8)
        cpu_cores = self.device_capabilities.get('cpu_cores', 4)
        
        return score >= 80 and memory_gb >= 16 and cpu_cores >= 6
    
    def get_recommended_settings(self) -> Dict[str, Any]:
        """获取推荐设置"""
        try:
            capabilities = self.device_capabilities
            recommendations = {}
            
            # 根据设备类型推荐设置
            if capabilities.get('is_4k', False):
                recommendations['display_mode'] = '4K电视模式'
                recommendations['viewing_distance'] = '3米'
                recommendations['icon_size'] = '大图标 (200px)'
                recommendations['image_quality'] = '高清'
            elif capabilities.get('screen_width', 1920) >= 1920:
                recommendations['display_mode'] = 'HD大屏模式'
                recommendations['viewing_distance'] = '2米'
                recommendations['icon_size'] = '中图标 (120px)'
                recommendations['image_quality'] = '标准'
            else:
                recommendations['display_mode'] = '标准模式'
                recommendations['viewing_distance'] = '1米'
                recommendations['icon_size'] = '小图标 (80px)'
                recommendations['image_quality'] = '压缩'
            
            # 根据性能推荐设置
            score = capabilities.get('compatibility_score', 0)
            if score >= 90:
                recommendations['performance_mode'] = '高性能模式'
                recommendations['features'] = ['预加载图片', '平滑缩放', '高质量显示']
            elif score >= 70:
                recommendations['performance_mode'] = '平衡模式'
                recommendations['features'] = ['标准显示', '内存优化']
            else:
                recommendations['performance_mode'] = '节能模式'
                recommendations['features'] = ['基础功能', '低资源占用']
            
            return recommendations
            
        except Exception as e:
            gesture_logger.log_error("自适应配置", f"推荐设置生成异常: {str(e)}")
            return {}


# 全局自适应配置实例
adaptive_config = AdaptiveConfig()


def get_adaptive_config() -> Dict[str, Any]:
    """获取自适应配置"""
    return adaptive_config.get_optimized_config()


def get_device_info() -> Dict[str, Any]:
    """获取设备信息"""
    return adaptive_config.get_device_info()


def is_4k_capable() -> bool:
    """检查是否支持4K"""
    return adaptive_config.is_4k_capable()


def is_high_performance() -> bool:
    """检查是否为高性能设备"""
    return adaptive_config.is_high_performance()


def get_recommended_settings() -> Dict[str, Any]:
    """获取推荐设置"""
    return adaptive_config.get_recommended_settings()


def main():
    """主函数 - 自适应配置工具"""
    try:
        print("🔧 自适应配置系统")
        print("="*50)
        
        # 加载自适应配置
        config = adaptive_config.load_adaptive_config()
        
        # 获取设备信息
        device_info = adaptive_config.get_device_info()
        
        # 获取推荐设置
        recommendations = adaptive_config.get_recommended_settings()
        
        print(f"🖥️  设备信息:")
        print(f"   分辨率: {device_info.get('screen_width', 0)}x{device_info.get('screen_height', 0)}")
        print(f"   内存: {device_info.get('memory_gb', 0):.1f}GB")
        print(f"   CPU: {device_info.get('cpu_cores', 0)}核")
        print(f"   4K支持: {'是' if device_info.get('is_4k', False) else '否'}")
        print(f"   兼容性得分: {device_info.get('compatibility_score', 0)}/100")
        
        print(f"\n💡 推荐设置:")
        for key, value in recommendations.items():
            if isinstance(value, list):
                print(f"   {key}: {', '.join(value)}")
            else:
                print(f"   {key}: {value}")
        
        print(f"\n⚙️  自适应配置已生成")
        print("   系统将根据设备能力自动调整参数")
        
        return config, device_info, recommendations
        
    except Exception as e:
        print(f"❌ 自适应配置失败: {str(e)}")
        return None, None, None


if __name__ == "__main__":
    main()
