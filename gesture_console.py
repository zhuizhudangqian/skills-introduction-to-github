#!/usr/bin/env python3
"""
手势识别系统 - 控制台版本（无图形界面）- 已禁用
解决显示界面问题，提供纯控制台操作

注意：此模块已被禁用，系统现在只使用改进版手势识别（gesture_detector_improved.py）
基于MediaPipe深度学习框架，精度更高，支持点赞和OK手势识别。

如需重新启用此模块，请取消注释相关代码。
"""

import cv2
import numpy as np
import time
import os
import json
from datetime import datetime
import logging

class GestureConsole:
    def __init__(self):
        self.cap = None
        self.running = False
        self.setup_logging()
        
    def setup_logging(self):
        """设置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('gesture_console.log', encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger('gesture_console')
        
    def start_camera(self):
        """启动摄像头"""
        try:
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                self.logger.error("无法打开摄像头")
                return False
                
            # 设置摄像头参数
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.cap.set(cv2.CAP_PROP_FPS, 30)
            
            self.logger.info("摄像头启动成功")
            return True
        except Exception as e:
            self.logger.error(f"摄像头启动失败: {e}")
            return False
    
    def detect_gesture(self, frame):
        """
        简单的手势检测（基于颜色和轮廓）- 已注释，系统现在只使用改进版手势识别
        
        注意：此方法已被注释，系统现在使用 gesture_detector_improved.py 中的
        ImprovedGestureDetector 类进行更精确的手势识别。
        """
        # 方案一的手势识别已被注释，系统现在只使用方案二的改进版手势识别
        # 基于MediaPipe深度学习框架，精度更高，支持点赞和OK手势
        
        # 以下代码已被注释，不再使用：
        """
        try:
            # 转换为HSV颜色空间
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            
            # 定义肤色范围
            lower_skin = np.array([0, 20, 70], dtype=np.uint8)
            upper_skin = np.array([20, 255, 255], dtype=np.uint8)
            
            # 创建掩码
            mask = cv2.inRange(hsv, lower_skin, upper_skin)
            
            # 形态学操作
            kernel = np.ones((3, 3), np.uint8)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
            
            # 查找轮廓
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                # 找到最大轮廓
                max_contour = max(contours, key=cv2.contourArea)
                area = cv2.contourArea(max_contour)
                
                if area > 1000:  # 面积阈值
                    # 计算轮廓的凸包
                    hull = cv2.convexHull(max_contour, returnPoints=False)
                    defects = cv2.convexityDefects(max_contour, hull)
                    
                    if defects is not None:
                        finger_count = 0
                        for i in range(defects.shape[0]):
                            s, e, f, d = defects[i, 0]
                            start = tuple(max_contour[s][0])
                            end = tuple(max_contour[e][0])
                            far = tuple(max_contour[f][0])
                            
                            # 计算角度
                            a = np.sqrt((end[0] - start[0])**2 + (end[1] - start[1])**2)
                            b = np.sqrt((far[0] - start[0])**2 + (far[1] - start[1])**2)
                            c = np.sqrt((end[0] - far[0])**2 + (end[1] - far[1])**2)
                            
                            angle = np.arccos((b**2 + c**2 - a**2) / (2*b*c))
                            
                            if angle <= np.pi/2 and d > 20000:
                                finger_count += 1
                        
                        # 根据手指数量判断手势
                        if finger_count == 0:
                            return "拳头"
                        elif finger_count == 1:
                            return "食指"
                        elif finger_count == 2:
                            return "V字"
                        elif finger_count == 3:
                            return "三指"
                        elif finger_count >= 4:
                            return "张开"
            
            return "无手势"
            
        except Exception as e:
            self.logger.error(f"手势检测错误: {e}")
            return "检测错误"
        """
        
        # 返回无手势，因为此方法已被禁用
        return "无手势"
    
    def save_frame(self, frame, gesture):
        """保存帧到文件"""
        try:
            if not os.path.exists("captured_frames"):
                os.makedirs("captured_frames")
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"captured_frames/frame_{timestamp}_{gesture}.jpg"
            
            # 在图片上添加文字
            cv2.putText(frame, f"Gesture: {gesture}", (10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.putText(frame, f"Time: {timestamp}", (10, 70), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            
            cv2.imwrite(filename, frame)
            self.logger.info(f"帧已保存: {filename}")
            return filename
        except Exception as e:
            self.logger.error(f"保存帧失败: {e}")
            return None
    
    def run_console_mode(self):
        """运行控制台模式"""
        print("=" * 60)
        print("🎥 手势识别系统 - 控制台版本")
        print("=" * 60)
        print("📋 操作说明:")
        print("  - 按 's' 键: 保存当前帧")
        print("  - 按 'q' 键: 退出系统")
        print("  - 按 'h' 键: 显示帮助")
        print("=" * 60)
        
        if not self.start_camera():
            print("❌ 摄像头启动失败")
            return
        
        self.running = True
        frame_count = 0
        last_gesture = ""
        gesture_stable_count = 0
        
        print("✅ 系统启动成功，开始手势检测...")
        print("💡 提示: 在摄像头前做手势，系统会检测并显示结果")
        
        try:
            while self.running:
                ret, frame = cap.read()
                if not ret:
                    self.logger.warning("无法读取摄像头画面")
                    continue
                
                frame_count += 1
                
                # 每10帧检测一次手势（提高性能）
                if frame_count % 10 == 0:
                    # gesture = self.detect_gesture(frame)  # 已注释，使用改进版手势识别
                    gesture = "无手势"  # 简单手势识别已禁用
                    
                    # 手势稳定检测
                    if gesture == last_gesture and gesture != "无手势":
                        gesture_stable_count += 1
                    else:
                        gesture_stable_count = 0
                        last_gesture = gesture
                    
                    # 显示检测结果
                    if gesture_stable_count >= 3:  # 连续3次检测到相同手势
                        print(f"🎯 检测到手势: {gesture}")
                        gesture_stable_count = 0
                
                # 检查键盘输入
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    print("👋 退出系统")
                    break
                elif key == ord('s'):
                    # gesture = self.detect_gesture(frame)  # 已注释，使用改进版手势识别
                    gesture = "无手势"  # 简单手势识别已禁用
                    filename = self.save_frame(frame, gesture)
                    if filename:
                        print(f"📸 帧已保存: {filename}")
                elif key == ord('h'):
                    print("\n📋 帮助信息:")
                    print("  s - 保存当前帧")
                    print("  q - 退出系统")
                    print("  h - 显示帮助")
                    print("  💡 在摄像头前做手势进行检测\n")
                
                # 显示帧率信息
                if frame_count % 100 == 0:
                    print(f"📊 已处理 {frame_count} 帧")
                    
        except KeyboardInterrupt:
            print("\n👋 用户中断，正在退出...")
        except Exception as e:
            self.logger.error(f"运行错误: {e}")
            print(f"❌ 系统错误: {e}")
        finally:
            self.cleanup()
    
    def cleanup(self):
        """清理资源"""
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()
        self.running = False
        self.logger.info("系统已关闭")

def main():
    """主函数"""
    print("🚀 启动手势识别系统...")
    
    # 检查OpenCV
    try:
        import cv2
        print(f"✅ OpenCV版本: {cv2.__version__}")
    except ImportError:
        print("❌ OpenCV未安装")
        return
    
    # 创建并运行系统
    system = GestureConsole()
    system.run_console_mode()

if __name__ == "__main__":
    main()
