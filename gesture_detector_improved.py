"""
改进版手势识别模块
使用更精准的算法进行实时手势检测
支持点赞和OK手势识别，提高检测精度和稳定性
"""

import cv2
import mediapipe as mp
import numpy as np
import threading
import time
import math
from typing import Optional, Callable, Tuple, List
from logger_config import gesture_logger


class ImprovedGestureDetector:
    """改进版手势检测器类"""
    
    def __init__(self, camera_index=0):
        """
        初始化改进版手势检测器
        
        Args:
            camera_index (int): 摄像头索引，默认为0
        """
        self.camera_index = camera_index
        self.cap = None
        self.is_running = False
        self.detection_thread = None
        
        # MediaPipe组件 - 延迟初始化
        self.mp_hands = None
        self.mp_drawing = None
        self.hands = None
        self._mediapipe_initialized = False
        
        # 手势回调函数
        self.gesture_callbacks = {
            'thumbs_up': None,
            'ok': None,
            'fist': None  # 添加拳头手势回调
        }
        
        # 改进的手势检测参数
        self.gesture_history = {
            'thumbs_up': [],
            'ok': [],
            'fist': []  # 添加拳头手势历史
        }
        self.history_size = 5  # 保持最近5帧的历史
        
        # 优化的置信度阈值配置
        self.gesture_thresholds = {
            'thumbs_up': 0.6,    # 降低点赞手势阈值
            'ok': 0.8,           # 保持OK手势阈值
            'fist': 0.7          # 提高拳头检测阈值，减少误判
        }
        
        self.gesture_cooldown = 0.1  # 减少冷却时间到0.1秒，允许快速连续手势
        self.last_gesture_time = {'thumbs_up': 0, 'ok': 0, 'fist': 0}
        
        # 手势稳定性检查 - 调整所需连续帧数
        self.gesture_stability = {
            'thumbs_up': {'count': 0, 'required': 2, 'last_reset': 0, 'consistency_check': True},
            'ok': {'count': 0, 'required': 2, 'last_reset': 0, 'consistency_check': True},  # 减少OK手势所需帧数
            'fist': {'count': 0, 'required': 3, 'last_reset': 0, 'consistency_check': True}  # 增加拳头检测稳定性
        }
        
        # 手部位置和角度检测
        self.hand_landmarks_history = []
        self.max_hand_history = 3
        
        gesture_logger.log_system_event("改进版手势检测器", "初始化完成")
    
    def _initialize_mediapipe(self):
        """延迟初始化MediaPipe组件"""
        if self._mediapipe_initialized:
            return True
        
        try:
            gesture_logger.log_system_event("改进版手势检测器", "开始初始化MediaPipe组件")
            
            # 导入MediaPipe组件
            import mediapipe as mp
            self.mp_hands = mp.solutions.hands
            self.mp_drawing = mp.solutions.drawing_utils
            
            # 初始化手部检测器
            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=3,
                min_detection_confidence=0.7,
                min_tracking_confidence=0.5
            )
            
            self._mediapipe_initialized = True
            gesture_logger.log_system_event("改进版手势检测器", "MediaPipe组件初始化完成")
            return True
            
        except Exception as e:
            gesture_logger.log_error("改进版手势检测器", f"MediaPipe初始化失败: {str(e)}")
            return False
    
    def set_gesture_callback(self, gesture_type: str, callback: Callable):
        """
        设置手势检测回调函数
        
        Args:
            gesture_type (str): 手势类型 ('thumbs_up' 或 'ok')
            callback (Callable): 回调函数
        """
        if gesture_type in self.gesture_callbacks:
            self.gesture_callbacks[gesture_type] = callback
            gesture_logger.log_system_event("改进版手势检测器", f"设置{gesture_type}手势回调")
    
    def _calculate_hand_angle(self, landmarks) -> float:
        """计算手部角度"""
        try:
            # 使用手腕、中指根部、中指指尖计算角度
            wrist = landmarks[0]
            middle_mcp = landmarks[9]
            middle_tip = landmarks[12]
            
            # 计算向量
            vec1 = np.array([middle_mcp.x - wrist.x, middle_mcp.y - wrist.y])
            vec2 = np.array([middle_tip.x - middle_mcp.x, middle_tip.y - middle_mcp.y])
            
            # 计算角度
            cos_angle = np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
            angle = np.arccos(np.clip(cos_angle, -1.0, 1.0))
            
            return angle
        except:
            return 0.0
    
    def _estimate_hand_scale(self, landmarks) -> float:
        """估算手掌尺度（归一化坐标系下的相对尺寸）"""
        try:
            # 采用食指掌根(5)与小指掌根(17)的距离作为手掌宽度
            p1 = landmarks[5]
            p2 = landmarks[17]
            dx = p1.x - p2.x
            dy = p1.y - p2.y
            palm_width = (dx * dx + dy * dy) ** 0.5
            # 兜底用手腕与中指掌根(9)的距离
            if palm_width <= 1e-6:
                w = landmarks[0]
                mcp = landmarks[9]
                dx2 = w.x - mcp.x
                dy2 = w.y - mcp.y
                palm_width = (dx2 * dx2 + dy2 * dy2) ** 0.5
            return max(palm_width, 1e-3)
        except:
            return 0.05
    
    def _detect_thumbs_up_improved(self, landmarks) -> float:
        """
        改进的点赞手势检测 - 平衡检测精度和概率
        
        Args:
            landmarks: MediaPipe手部关键点
            
        Returns:
            float: 置信度分数 (0.0-1.0)
        """
        try:
            # 获取关键点
            thumb_tip = landmarks[4]
            thumb_mcp = landmarks[2]
            thumb_ip = landmarks[3]
            index_tip = landmarks[8]
            
            # 动态尺度，用于阈值自适应
            scale = self._estimate_hand_scale(landmarks)
            
            # 1. 检查大拇指是否向上：使用尺度自适应差值（进一步放宽以提高召回）
            thumb_up = (thumb_mcp.y - thumb_tip.y) > (0.06 * scale)
            
            # 2. 检查大拇指是否伸直：保持严格检查
            thumb_straight = self._is_thumb_straight(landmarks)
            
            # 3. 检查其他手指是否弯曲：保持3个手指要求
            curled_fingers = self._count_curled_fingers(landmarks)
            
            # 4. 稍微放宽手部朝向检查
            hand_orientation = self._check_hand_orientation_relaxed(landmarks)
            
            # 5. 反拳头保护：若其他四指全部弯曲且大拇指未明显上举，则视为拳头而非点赞
            is_potential_fist = (curled_fingers >= 3) and not (thumb_tip.y < thumb_mcp.y - 0.02)
            if is_potential_fist:
                return 0.0

            # 6. 去除 OK 手势抑制：点赞只要求拇指上举、其他手指蜷缩

            # 7. 综合评分 - 严格点赞：拇指伸直上举，其他手指需蜷缩
            if thumb_up and thumb_straight and hand_orientation:
                if curled_fingers >= 4:
                    return 1.0  # 拇指上举且其他四指全部蜷缩
                elif curled_fingers >= 3:
                    return 0.95  # 拇指上举且至少三指蜷缩
                elif curled_fingers >= 2:
                    # 拇指信号很强时，放宽到2指蜷缩
                    strong_thumb_signal = (thumb_mcp.y - thumb_tip.y) > (0.12 * scale)
                    return 0.8 if strong_thumb_signal else 0.0
                else:
                    return 0.0  # 其他手指未满足蜷缩条件
            return 0.0  # 不满足基本条件
                
        except Exception as e:
            gesture_logger.log_error("手势检测", f"改进版点赞手势检测异常: {str(e)}")
            return 0.0
    
    def _is_thumb_straight(self, landmarks) -> bool:
        """检查大拇指是否伸直 - 保持严格但合理"""
        try:
            thumb_tip = landmarks[4]
            thumb_ip = landmarks[3]  # 大拇指中间关节
            thumb_mcp = landmarks[2]  # 大拇指掌根
            
            # 方法1：检查大拇指尖是否在中间关节的延长线上（向上）
            thumb_straight_up = thumb_tip.y < thumb_ip.y
            
            # 方法2：检查大拇指的长度比例 - 稍微放宽要求
            dist_tip_mcp = ((thumb_tip.x - thumb_mcp.x) ** 2 + (thumb_tip.y - thumb_mcp.y) ** 2) ** 0.5
            dist_ip_mcp = ((thumb_ip.x - thumb_mcp.x) ** 2 + (thumb_ip.y - thumb_mcp.y) ** 2) ** 0.5
            
            thumb_length_ok = dist_tip_mcp > dist_ip_mcp * 0.75  # 稍微放宽长度要求
            
            # 两个条件都满足才认为大拇指伸直
            return thumb_straight_up and thumb_length_ok
        except:
            return False
    
    def _count_curled_fingers(self, landmarks) -> int:
        """计算弯曲的手指数量（除大拇指外） - 使用更严格的判断"""
        try:
            curled_count = 0
            # 检查食指、中指、无名指、小指
            # 使用指尖、中间关节、掌根三个点来判断弯曲
            finger_triplets = [
                (8, 6, 5),   # 食指：指尖, 中间关节, 掌根
                (12, 10, 9), # 中指：指尖, 中间关节, 掌根
                (16, 14, 13), # 无名指：指尖, 中间关节, 掌根
                (20, 18, 17)  # 小指：指尖, 中间关节, 掌根
            ]
            
            for tip_idx, pip_idx, mcp_idx in finger_triplets:
                tip = landmarks[tip_idx]
                pip = landmarks[pip_idx]
                mcp = landmarks[mcp_idx]
                
                # 手指弯曲的判断：指尖低于中间关节，且中间关节低于掌根
                is_curled = (tip.y > pip.y) and (pip.y > mcp.y)
                
                if is_curled:
                    curled_count += 1
                    
            return curled_count
        except:
            return 0
    
    def _check_hand_orientation_relaxed(self, landmarks) -> bool:
        """稍微放宽的手部朝向检查"""
        try:
            wrist = landmarks[0]
            middle_mcp = landmarks[9]
            
            hand_direction = middle_mcp.x - wrist.x
            
            # 稍微放宽范围，但仍保持合理限制
            return -0.5 < hand_direction < 0.5
        except:
            return True  # 出错时默认通过，避免过度限制
    
    
    def _detect_ok_gesture_improved(self, landmarks) -> float:
        """
        改进的OK手势检测 - 使用新的算法逻辑
        
        Args:
            landmarks: MediaPipe手部关键点
            
        Returns:
            float: 置信度分数 (0.0-1.0)
        """
        try:
            # 获取关键点坐标
            thumb_tip = landmarks[4]
            index_tip = landmarks[8]
            
            # 计算拇指和食指之间的距离
            dist_thumb_index = ((thumb_tip.x - index_tip.x) ** 2 + (thumb_tip.y - index_tip.y) ** 2) ** 0.5
            
            # 检查其他手指是否伸直：指尖(12,16,20)高于对应中间关节(10,14,18)
            finger_straight = (landmarks[12].y < landmarks[10].y and
                               landmarks[16].y < landmarks[14].y and
                               landmarks[20].y < landmarks[18].y)
            
            # 反拳头保护：如果四指弯曲明显，则不判定为OK
            four_fingers_curled = (
                landmarks[8].y > landmarks[6].y and
                landmarks[12].y > landmarks[10].y and
                landmarks[16].y > landmarks[14].y and
                landmarks[20].y > landmarks[18].y
            )

            if four_fingers_curled:
                return 0.0

            # 根据新逻辑计算置信度
            if dist_thumb_index < 0.045 and finger_straight:
                return 1.0  # 完全匹配新逻辑
            elif dist_thumb_index < 0.045:
                return 0.0  # 避免部分匹配造成误判
            elif finger_straight:
                return 0.0  # 避免仅凭三指伸直误判
            else:
                return 0.0  # 都不满足
            
        except Exception as e:
            gesture_logger.log_error("手势检测", f"改进版OK手势检测异常: {str(e)}")
            return 0.0
    
    def _detect_fist_gesture(self, landmarks) -> float:
        """
        拳头手势检测 - 用于负样本检测，防止误识别为点赞
        
        Args:
            landmarks: MediaPipe手部关键点
            
        Returns:
            float: 置信度分数 (0.0-1.0)
        """
        try:
            # 检查大拇指是否弯曲：大拇指尖(4)低于掌根(2)
            thumb_curled = landmarks[4].y > landmarks[2].y
            
            # 检查其他手指是否弯曲：指尖(8,12,16,20)均高于对应中间关节(6,10,14,18)
            other_fingers_curled = (landmarks[8].y > landmarks[6].y and
                                   landmarks[12].y > landmarks[10].y and
                                   landmarks[16].y > landmarks[14].y and
                                   landmarks[20].y > landmarks[18].y)
            
            # 计算拳头置信度
            if thumb_curled and other_fingers_curled:
                return 1.0  # 完全匹配拳头手势
            elif other_fingers_curled:
                return 0.7  # 其他手指弯曲但大拇指不弯曲
            elif thumb_curled:
                return 0.4  # 只有大拇指弯曲
            else:
                return 0.0  # 都不满足
            
        except Exception as e:
            gesture_logger.log_error("手势检测", f"拳头手势检测异常: {str(e)}")
            return 0.0
    
    def _check_gesture_exclusivity(self, landmarks) -> Tuple[str, float]:
        """
        改进的手势互斥性检查 - 完全禁用拳头手势返回
        
        Args:
            landmarks: MediaPipe手部关键点
            
        Returns:
            Tuple[str, float]: (手势类型, 置信度)
        """
        try:
            # 1. 检测所有手势
            thumbs_up_confidence = self._detect_thumbs_up_improved(landmarks)
            ok_confidence = self._detect_ok_gesture_improved(landmarks)
            fist_confidence = self._detect_fist_gesture(landmarks)
            
            # 2. 完全禁用拳头手势返回 - 无论置信度多高都不返回
            # 拳头手势仅用于负样本检测，不返回给用户
            
            # 3. 若拳头概率中等及以上，直接抑制所有icon
            if fist_confidence >= 0.6:
                return 'none', 0.0

            # 4. 如果点赞手势置信度较高，优先返回点赞
            if thumbs_up_confidence > 0.6:  # 保持合理的点赞门槛
                return 'thumbs_up', thumbs_up_confidence
            
            # 5. 如果OK手势置信度很高，返回OK
            if ok_confidence > 0.75:
                return 'ok', ok_confidence
            
            # 6. 正常选择置信度最高的手势（排除拳头）
            gestures = [
                ('thumbs_up', thumbs_up_confidence),
                ('ok', ok_confidence)
                # 完全排除拳头手势
            ]
            
            # 过滤掉置信度低于阈值的手势
            valid_gestures = [(gesture_type, conf) for gesture_type, conf in gestures 
                            if conf > self.gesture_thresholds.get(gesture_type, 0.5)]
            
            if not valid_gestures:
                return 'none', 0.0
            
            # 返回置信度最高的手势
            best_gesture = max(valid_gestures, key=lambda x: x[1])
            return best_gesture
            
        except Exception as e:
            gesture_logger.log_error("手势检测", f"手势互斥性检查异常: {str(e)}")
            return 'none', 0.0
    
    def _process_frame_improved(self, frame):
        """
        改进的帧处理函数
        
        Args:
            frame: 输入图像帧
            
        Returns:
            tuple: (处理后的图像, 检测到的手势列表)
        """
        try:
            # 确保MediaPipe已初始化
            if not self._initialize_mediapipe():
                return frame, []
            
            # 转换BGR到RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # 进行手部检测
            results = self.hands.process(rgb_frame)
            
            detected_gestures = []
            
            if results.multi_hand_landmarks:
                for hand_landmarks in results.multi_hand_landmarks:
                    # 绘制手部关键点
                    self.mp_drawing.draw_landmarks(
                        frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS
                    )
                    
                    # 更新手部历史
                    self.hand_landmarks_history.append(hand_landmarks.landmark)
                    if len(self.hand_landmarks_history) > self.max_hand_history:
                        self.hand_landmarks_history.pop(0)
                    
                    current_time = time.time()
                    
                    # 使用手势互斥性检查
                    gesture_type, confidence = self._check_gesture_exclusivity(hand_landmarks.landmark)
                    
                    if gesture_type != 'none':
                        # 更新对应手势的稳定性计数
                        if gesture_type in self.gesture_stability:
                            self.gesture_stability[gesture_type]['count'] += 1
                            self.gesture_stability[gesture_type]['last_reset'] = current_time
                            
                            # 检查是否达到稳定检测次数且冷却时间已过
                            if (self.gesture_stability[gesture_type]['count'] >= self.gesture_stability[gesture_type]['required'] and
                                current_time - self.last_gesture_time[gesture_type] > self.gesture_cooldown):
                                
                                # 获取手部中心位置
                                hand_center = self._get_hand_center(hand_landmarks.landmark)
                                detected_gestures.append({
                                    'type': gesture_type,
                                    'position': hand_center,
                                    'confidence': confidence
                                })
                                self.last_gesture_time[gesture_type] = current_time
                                self.gesture_stability[gesture_type]['count'] = 0
                                
                                # 记录手势检测日志
                                gesture_names = {
                                    'thumbs_up': '点赞手势',
                                    'ok': 'OK手势',
                                    'fist': '拳头手势'
                                }
                                gesture_logger.log_gesture_detected(f'{gesture_names.get(gesture_type, gesture_type)} (置信度: {confidence:.2f})')
                    else:
                        # 重置所有手势的稳定性计数
                        for gesture in self.gesture_stability:
                            if current_time - self.gesture_stability[gesture]['last_reset'] > 0.5:
                                self.gesture_stability[gesture]['count'] = 0
            
            return frame, detected_gestures
            
        except Exception as e:
            gesture_logger.log_error("手势检测", f"改进版帧处理异常: {str(e)}")
            return frame, []
    
    def _detection_loop(self):
        """改进的手势检测主循环"""
        gesture_logger.log_system_event("改进版手势检测器", "开始检测循环")
        
        while self.is_running:
            try:
                ret, frame = self.cap.read()
                if not ret:
                    gesture_logger.log_error("手势检测", "无法读取摄像头画面")
                    break
                
                # 处理帧
                processed_frame, gestures = self._process_frame_improved(frame)
                
                # 触发手势回调
                for gesture in gestures:
                    gesture_type = gesture['type'] if isinstance(gesture, dict) else gesture
                    if gesture_type in self.gesture_callbacks and self.gesture_callbacks[gesture_type]:
                        try:
                            # 传递手势数据给回调函数
                            if isinstance(gesture, dict):
                                self.gesture_callbacks[gesture_type](gesture)
                            else:
                                self.gesture_callbacks[gesture_type]()
                        except Exception as e:
                            gesture_logger.log_error("手势回调", f"手势{gesture_type}回调执行异常: {str(e)}")
                
            except Exception as e:
                gesture_logger.log_error("手势检测", f"改进版检测循环异常: {str(e)}")
                time.sleep(0.1)
        
        gesture_logger.log_system_event("改进版手势检测器", "检测循环结束")
    
    def start_detection(self):
        """开始改进版手势检测"""
        try:
            gesture_logger.log_system_event("改进版手势检测器", "开始初始化摄像头")
            
            # 初始化摄像头
            self.cap = cv2.VideoCapture(self.camera_index)
            if not self.cap.isOpened():
                raise Exception(f"无法打开摄像头 {self.camera_index}")
            
            # 设置摄像头参数
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            self.cap.set(cv2.CAP_PROP_FPS, 30)
            
            # 初始化MediaPipe
            if not self._initialize_mediapipe():
                raise Exception("MediaPipe初始化失败")
            
            self.is_running = True
            
            # 启动检测线程
            self.detection_thread = threading.Thread(target=self._detection_loop, daemon=True)
            self.detection_thread.start()
            
            gesture_logger.log_system_event("改进版手势检测器", "改进版手势检测启动完成")
            
        except Exception as e:
            gesture_logger.log_error("改进版手势检测器", f"启动检测失败: {str(e)}")
            if self.cap:
                self.cap.release()
                self.cap = None
            raise
    
    def stop_detection(self):
        """停止改进版手势检测"""
        try:
            self.is_running = False
            
            if self.detection_thread and self.detection_thread.is_alive():
                self.detection_thread.join(timeout=2)
            
            if self.cap:
                self.cap.release()
            
            cv2.destroyAllWindows()
            
            gesture_logger.log_system_event("改进版手势检测器", "停止改进版手势检测")
            
        except Exception as e:
            gesture_logger.log_error("改进版手势检测器", f"停止检测异常: {str(e)}")
    
    def _get_hand_center(self, landmarks) -> Tuple[float, float]:
        """
        计算手部中心位置
        
        Args:
            landmarks: MediaPipe手部关键点
            
        Returns:
            Tuple[float, float]: 归一化坐标 (x, y)
        """
        try:
            # 使用手腕位置作为手部中心
            wrist = landmarks[0]  # 手腕关键点
            return (wrist.x, wrist.y)
        except Exception as e:
            gesture_logger.log_error("手势检测", f"计算手部中心位置异常: {str(e)}")
            return (0.5, 0.5)  # 默认屏幕中央
    
    def __del__(self):
        """析构函数，确保资源释放"""
        self.stop_detection()
