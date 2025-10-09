"""
统一图片处理器
整合运行时缓存和4K预处理功能
支持智能缓存、预加载、4K优化、批量处理等功能
"""

import cv2
import numpy as np
import os
import sys
import time
import threading
from typing import Optional, Dict, Tuple, List, Union
from PIL import Image, ImageFilter, ImageEnhance
from logger_config import gesture_logger


class UnifiedImageProcessor:
    """统一图片处理器 - 整合所有图片处理功能"""
    
    def __init__(self, max_cache_size: int = 20, max_memory_mb: int = 500, 
                 target_resolution: Tuple[int, int] = (3840, 2160)):
        """
        初始化统一图片处理器
        
        Args:
            max_cache_size (int): 最大缓存图片数量
            max_memory_mb (int): 最大内存使用量（MB）
            target_resolution (Tuple[int, int]): 目标分辨率，默认4K
        """
        # 缓存配置
        self.max_cache_size = max_cache_size
        self.max_memory_bytes = max_memory_mb * 1024 * 1024
        self.target_resolution = target_resolution
        
        # 图片缓存
        self.image_cache: Dict[str, dict] = {}
        self.cache_lock = threading.Lock()
        
        # 预加载配置
        self.preload_thread = None
        self.preload_running = False
        
        # 内存监控
        self.current_memory_usage = 0
        self.last_cleanup_time = 0
        self.cleanup_interval = 60  # 60秒清理一次
        
        # 4K处理配置
        self.quality = 85  # 图片质量
        self.max_file_size = 50 * 1024 * 1024  # 50MB
        self.supported_formats = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.webp']
        
        gesture_logger.log_system_event("统一图片处理器", "初始化完成")
    
    # ==================== 运行时缓存功能 ====================
    
    def preload_images(self, image_paths: List[str], screen_width: int, screen_height: int):
        """
        预加载图片列表
        
        Args:
            image_paths (List[str]): 图片路径列表
            screen_width (int): 屏幕宽度
            screen_height (int): 屏幕高度
        """
        try:
            if self.preload_running:
                gesture_logger.log_system_event("统一图片处理器", "预加载已在进行中，跳过")
                return
            
            self.preload_running = True
            self.preload_thread = threading.Thread(
                target=self._preload_worker,
                args=(image_paths, screen_width, screen_height),
                daemon=True
            )
            self.preload_thread.start()
            
            gesture_logger.log_system_event("统一图片处理器", f"开始预加载 {len(image_paths)} 张图片")
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"预加载图片异常: {str(e)}")
            self.preload_running = False
    
    def _preload_worker(self, image_paths: List[str], screen_width: int, screen_height: int):
        """预加载工作线程"""
        try:
            for image_path in image_paths:
                if not self.preload_running:
                    break
                
                try:
                    # 检查是否已缓存
                    with self.cache_lock:
                        if image_path in self.image_cache:
                            continue
                    
                    # 加载并处理图片
                    processed_img = self._load_and_process_image(image_path, screen_width, screen_height)
                    
                    if processed_img is not None:
                        # 缓存处理后的图片
                        self._cache_processed_image(image_path, processed_img)
                        gesture_logger.log_system_event("统一图片处理器", f"预加载完成: {os.path.basename(image_path)}")
                    
                    # 检查内存使用情况
                    self._check_memory_usage()
                    
                except Exception as e:
                    gesture_logger.log_error("统一图片处理器", f"预加载单张图片异常: {str(e)}")
                    continue
            
            gesture_logger.log_system_event("统一图片处理器", "预加载完成")
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"预加载工作线程异常: {str(e)}")
        finally:
            self.preload_running = False
    
    def get_processed_image(self, image_path: str) -> Optional[np.ndarray]:
        """获取处理后的图片"""
        try:
            with self.cache_lock:
                if image_path in self.image_cache:
                    # 更新访问信息
                    cache_item = self.image_cache[image_path]
                    cache_item['last_access'] = time.time()
                    cache_item['access_count'] += 1
                    
                    return cache_item['image'].copy()
            
            return None
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"获取缓存图片异常: {str(e)}")
            return None
    
    def _load_and_process_image(self, image_path: str, screen_width: int, screen_height: int) -> Optional[np.ndarray]:
        """加载并处理图片"""
        try:
            if not os.path.exists(image_path):
                return None
            
            # 使用PIL加载图片（支持中文路径）
            pil_img = Image.open(image_path)
            img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
            
            if img is None:
                return None
            
            # 根据屏幕尺寸优化图片
            return self._optimize_image_for_screen(img, screen_width, screen_height)
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"加载处理图片异常: {str(e)}")
            return None
    
    def _optimize_image_for_screen(self, img: np.ndarray, screen_width: int, screen_height: int) -> np.ndarray:
        """根据屏幕尺寸优化图片"""
        try:
            img_height, img_width = img.shape[:2]
            
            # 如果图片太大，进行智能缩放
            if img_width > screen_width or img_height > screen_height:
                # 计算合适的缩放比例
                scale_x = screen_width / img_width
                scale_y = screen_height / img_height
                scale = min(scale_x, scale_y)
                
                # 如果缩放比例太小，使用更保守的缩放
                if scale < 0.5:
                    scale = 0.5
                
                new_width = int(img_width * scale)
                new_height = int(img_height * scale)
                
                # 使用高质量缩放
                img_resized = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_LANCZOS4)
                
                gesture_logger.log_system_event("统一图片处理器", f"图片优化: {img.shape} -> {img_resized.shape}")
                return img_resized
            else:
                # 图片尺寸合适，直接返回
                return img
                
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"优化图片异常: {str(e)}")
            return img
    
    def _cache_processed_image(self, image_path: str, processed_img: np.ndarray):
        """缓存处理后的图片"""
        try:
            with self.cache_lock:
                # 计算内存使用量
                memory_usage = processed_img.nbytes
                
                # 检查是否超过单张图片限制
                if memory_usage > self.max_memory_bytes // 4:  # 单张图片不超过总内存的1/4
                    gesture_logger.log_system_event("统一图片处理器", f"图片太大，不缓存: {memory_usage} bytes")
                    return
                
                # 添加到缓存
                self.image_cache[image_path] = {
                    'image': processed_img.copy(),
                    'memory_usage': memory_usage,
                    'last_access': time.time(),
                    'access_count': 0
                }
                
                self.current_memory_usage += memory_usage
                
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"缓存图片异常: {str(e)}")
    
    def _check_memory_usage(self):
        """检查内存使用情况"""
        try:
            current_time = time.time()
            
            # 定期清理
            if current_time - self.last_cleanup_time > self.cleanup_interval:
                self._cleanup_cache()
                self.last_cleanup_time = current_time
            
            # 如果内存使用超限，立即清理
            if self.current_memory_usage > self.max_memory_bytes:
                gesture_logger.log_system_event("统一图片处理器", f"内存使用超限，清理缓存: {self.current_memory_usage} bytes")
                self._cleanup_cache()
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"检查内存使用异常: {str(e)}")
    
    def _cleanup_cache(self):
        """清理缓存"""
        try:
            with self.cache_lock:
                if not self.image_cache:
                    return
                
                # 按访问频率和最后访问时间排序
                sorted_items = sorted(
                    self.image_cache.items(),
                    key=lambda x: (x[1]['access_count'], x[1]['last_access'])
                )
                
                # 删除最不常用的50%缓存
                delete_count = len(sorted_items) // 2
                for i in range(delete_count):
                    key, item = sorted_items[i]
                    self.current_memory_usage -= item['memory_usage']
                    del self.image_cache[key]
                
                gesture_logger.log_system_event("统一图片处理器", f"清理了 {delete_count} 个缓存图片")
                
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"清理缓存异常: {str(e)}")
    
    # ==================== 4K预处理功能 ====================
    
    def process_image_for_4k(self, input_path: str, output_path: str = None) -> str:
        """
        处理图片适配4K显示
        
        Args:
            input_path: 输入图片路径
            output_path: 输出图片路径，None时自动生成
            
        Returns:
            处理后的图片路径
        """
        try:
            gesture_logger.log_system_event("统一图片处理器", f"开始4K处理图片: {input_path}")
            
            # 打开图片
            with Image.open(input_path) as img:
                # 获取原始信息
                original_size = img.size
                original_format = img.format
                
                gesture_logger.log_system_event("统一图片处理器", 
                    f"原始图片: {original_size[0]}x{original_size[1]}, 格式: {original_format}")
                
                # 处理图片
                processed_img = self._process_image_for_4k(img)
                
                # 生成输出路径
                if output_path is None:
                    output_path = self._generate_output_path(input_path)
                
                # 保存图片
                self._save_optimized_image(processed_img, output_path)
                
                # 检查文件大小
                file_size = os.path.getsize(output_path)
                gesture_logger.log_system_event("统一图片处理器", 
                    f"4K处理完成: {output_path}, 大小: {file_size / (1024*1024):.1f}MB")
                
                return output_path
                
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"4K处理图片失败: {str(e)}")
            raise
    
    def _process_image_for_4k(self, img: Image.Image) -> Image.Image:
        """处理图片为4K格式"""
        try:
            # 转换为RGB模式
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # 智能缩放
            processed_img = self._smart_resize_for_4k(img)
            
            # 优化图片质量
            processed_img = self._optimize_quality(processed_img)
            
            return processed_img
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"4K图片处理异常: {str(e)}")
            raise
    
    def _smart_resize_for_4k(self, img: Image.Image) -> Image.Image:
        """智能缩放图片到4K"""
        try:
            original_size = img.size
            target_size = self.target_resolution
            
            # 计算缩放比例
            scale_x = target_size[0] / original_size[0]
            scale_y = target_size[1] / original_size[1]
            
            # 选择较小的缩放比例以保持宽高比
            scale = min(scale_x, scale_y)
            
            # 计算新尺寸
            new_width = int(original_size[0] * scale)
            new_height = int(original_size[1] * scale)
            
            gesture_logger.log_system_event("统一图片处理器", 
                f"4K缩放比例: {scale:.2f}, 新尺寸: {new_width}x{new_height}")
            
            # 使用高质量缩放
            resized_img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # 如果图片小于目标尺寸，居中放置
            if new_width < target_size[0] or new_height < target_size[1]:
                # 创建目标尺寸的白色背景
                final_img = Image.new('RGB', target_size, (255, 255, 255))
                
                # 计算居中位置
                x = (target_size[0] - new_width) // 2
                y = (target_size[1] - new_height) // 2
                
                # 粘贴图片
                final_img.paste(resized_img, (x, y))
                
                return final_img
            else:
                return resized_img
                
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"4K智能缩放异常: {str(e)}")
            raise
    
    def _optimize_quality(self, img: Image.Image) -> Image.Image:
        """优化图片质量"""
        try:
            # 锐化处理
            img = self._apply_sharpening(img)
            
            # 对比度调整
            img = self._adjust_contrast(img)
            
            # 色彩优化
            img = self._optimize_colors(img)
            
            return img
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"质量优化异常: {str(e)}")
            raise
    
    def _apply_sharpening(self, img: Image.Image) -> Image.Image:
        """应用锐化"""
        try:
            # 轻微锐化
            sharpened = img.filter(ImageFilter.UnsharpMask(radius=1, percent=150, threshold=3))
            return sharpened
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"锐化处理异常: {str(e)}")
            return img
    
    def _adjust_contrast(self, img: Image.Image) -> Image.Image:
        """调整对比度"""
        try:
            enhancer = ImageEnhance.Contrast(img)
            enhanced = enhancer.enhance(1.1)  # 轻微增强对比度
            return enhanced
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"对比度调整异常: {str(e)}")
            return img
    
    def _optimize_colors(self, img: Image.Image) -> Image.Image:
        """优化色彩"""
        try:
            # 轻微增强饱和度
            enhancer = ImageEnhance.Color(img)
            enhanced = enhancer.enhance(1.05)
            return enhanced
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"色彩优化异常: {str(e)}")
            return img
    
    def _save_optimized_image(self, img: Image.Image, output_path: str):
        """保存优化后的图片"""
        try:
            # 确保输出目录存在
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            # 保存为JPEG格式，优化质量
            img.save(output_path, 'JPEG', quality=self.quality, optimize=True)
            
            # 检查文件大小
            file_size = os.path.getsize(output_path)
            if file_size > self.max_file_size:
                gesture_logger.log_system_event("统一图片处理器", 
                    f"文件过大: {file_size / (1024*1024):.1f}MB，尝试压缩")
                
                # 降低质量重新保存
                new_quality = max(60, self.quality - 10)
                img.save(output_path, 'JPEG', quality=new_quality, optimize=True)
                
                new_size = os.path.getsize(output_path)
                gesture_logger.log_system_event("统一图片处理器", 
                    f"压缩完成: {new_size / (1024*1024):.1f}MB")
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"保存图片异常: {str(e)}")
            raise
    
    def _generate_output_path(self, input_path: str) -> str:
        """生成输出路径"""
        try:
            # 获取文件名和扩展名
            base_name = os.path.splitext(os.path.basename(input_path))[0]
            output_dir = os.path.join(os.path.dirname(input_path), '4k_optimized')
            
            # 创建输出目录
            os.makedirs(output_dir, exist_ok=True)
            
            # 生成输出路径
            output_path = os.path.join(output_dir, f"{base_name}_4k.jpg")
            
            return output_path
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"生成输出路径异常: {str(e)}")
            raise
    
    # ==================== 批量处理功能 ====================
    
    def batch_process_images(self, input_dir: str, output_dir: str = None) -> List[str]:
        """
        批量处理图片
        
        Args:
            input_dir: 输入目录
            output_dir: 输出目录，None时自动生成
            
        Returns:
            处理后的图片路径列表
        """
        try:
            gesture_logger.log_system_event("统一图片处理器", f"开始批量处理: {input_dir}")
            
            # 获取所有图片文件
            image_files = []
            for file in os.listdir(input_dir):
                if any(file.lower().endswith(ext) for ext in self.supported_formats):
                    image_files.append(os.path.join(input_dir, file))
            
            gesture_logger.log_system_event("统一图片处理器", f"找到 {len(image_files)} 张图片")
            
            # 处理每张图片
            processed_files = []
            for i, image_file in enumerate(image_files, 1):
                try:
                    gesture_logger.log_system_event("统一图片处理器", 
                        f"处理第 {i}/{len(image_files)} 张图片: {os.path.basename(image_file)}")
                    
                    processed_file = self.process_image_for_4k(image_file, output_dir)
                    processed_files.append(processed_file)
                    
                except Exception as e:
                    gesture_logger.log_error("统一图片处理器", 
                        f"处理图片失败: {image_file} - {str(e)}")
                    continue
            
            gesture_logger.log_system_event("统一图片处理器", 
                f"批量处理完成: {len(processed_files)}/{len(image_files)} 张图片")
            
            return processed_files
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"批量处理异常: {str(e)}")
            raise
    
    # ==================== 工具方法 ====================
    
    def get_cache_stats(self) -> Dict[str, any]:
        """获取缓存统计信息"""
        try:
            with self.cache_lock:
                total_access = sum(item['access_count'] for item in self.image_cache.values())
                avg_access = total_access / len(self.image_cache) if self.image_cache else 0
                
                return {
                    'cache_size': len(self.image_cache),
                    'memory_usage': self.current_memory_usage,
                    'max_memory': self.max_memory_bytes,
                    'total_access': total_access,
                    'avg_access': avg_access,
                    'preload_running': self.preload_running
                }
                
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"获取缓存统计异常: {str(e)}")
            return {'cache_size': 0, 'memory_usage': 0, 'max_memory': 0, 'total_access': 0, 'avg_access': 0, 'preload_running': False}
    
    def clear_cache(self):
        """清理所有缓存"""
        try:
            with self.cache_lock:
                self.image_cache.clear()
                self.current_memory_usage = 0
                gesture_logger.log_system_event("统一图片处理器", "缓存已清理")
                
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"清理缓存异常: {str(e)}")
    
    def stop_preload(self):
        """停止预加载"""
        try:
            self.preload_running = False
            if self.preload_thread and self.preload_thread.is_alive():
                self.preload_thread.join(timeout=5)
            gesture_logger.log_system_event("统一图片处理器", "预加载已停止")
            
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"停止预加载异常: {str(e)}")
    
    def get_image_info(self, image_path: str) -> dict:
        """获取图片信息"""
        try:
            with Image.open(image_path) as img:
                return {
                    'size': img.size,
                    'format': img.format,
                    'mode': img.mode,
                    'file_size': os.path.getsize(image_path),
                    'is_4k': img.size[0] >= 3840 and img.size[1] >= 2160
                }
        except Exception as e:
            gesture_logger.log_error("统一图片处理器", f"获取图片信息异常: {str(e)}")
            return {}
    
    def __del__(self):
        """析构函数"""
        try:
            # 避免在析构函数中调用日志，防止循环引用
            self.preload_running = False
            if hasattr(self, 'preload_thread') and self.preload_thread and self.preload_thread.is_alive():
                self.preload_thread.join(timeout=1)
            if hasattr(self, 'image_cache'):
                self.image_cache.clear()
        except:
            pass


# 全局处理器实例
unified_image_processor = UnifiedImageProcessor()


def main():
    """主函数 - 命令行工具"""
    if len(sys.argv) < 2:
        print("用法: python unified_image_processor.py <输入路径> [输出路径]")
        print("示例: python unified_image_processor.py content/images/")
        print("示例: python unified_image_processor.py image.jpg output.jpg")
        sys.exit(1)
    
    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    try:
        if os.path.isdir(input_path):
            # 批量处理目录
            processed_files = unified_image_processor.batch_process_images(input_path, output_path)
            print(f"✅ 批量处理完成: {len(processed_files)} 张图片")
        else:
            # 处理单张图片
            processed_file = unified_image_processor.process_image_for_4k(input_path, output_path)
            print(f"✅ 图片处理完成: {processed_file}")
            
    except Exception as e:
        print(f"❌ 处理失败: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
