"""
Web管理后台模块
使用Flask提供远程管理功能
支持内容上传、替换和系统状态查看
"""

import os
import json
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from werkzeug.utils import secure_filename
import threading
from typing import Optional
from logger_config import gesture_logger


class WebAdmin:
    """Web管理后台类"""
    
    def __init__(self, content_manager, host='0.0.0.0', port=5000):
        """
        初始化Web管理后台
        
        Args:
            content_manager: 内容管理器实例
            host (str): 服务器地址
            port (int): 服务器端口
        """
        self.content_manager = content_manager
        self.host = host
        self.port = port
        
        # 创建Flask应用
        self.app = Flask(__name__)
        self.app.secret_key = 'gesture_system_secret_key_2024'
        
        # 配置上传
        self.app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB
        self.upload_folder = 'content'
        self.allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'txt', 'json'}
        
        # 系统状态
        self.system_status = {
            'gesture_detector': False,
            'display_interface': False,
            'content_manager': False,
            'last_gesture_time': None,
            'total_gestures': 0
        }
        
        # 设置路由
        self._setup_routes()
        
        gesture_logger.log_system_event("Web管理后台", "初始化完成")
    
    def _allowed_file(self, filename):
        """检查文件扩展名是否允许"""
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in self.allowed_extensions
    
    def _setup_routes(self):
        """设置Flask路由"""
        
        @self.app.route('/')
        def index():
            """主页"""
            return render_template('admin.html', 
                                 system_status=self.system_status,
                                 content_files=self._get_content_files())
        
        @self.app.route('/upload', methods=['POST'])
        def upload_file():
            """文件上传"""
            try:
                if 'file' not in request.files:
                    flash('没有选择文件')
                    return redirect(url_for('index'))
                
                file = request.files['file']
                content_type = request.form.get('content_type', 'images')
                
                if file.filename == '':
                    flash('没有选择文件')
                    return redirect(url_for('index'))
                
                if file and self._allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    
                    # 确定保存路径
                    if content_type == 'images':
                        save_path = os.path.join(self.content_manager.images_dir, filename)
                    elif content_type == 'texts':
                        save_path = os.path.join(self.content_manager.texts_dir, filename)
                    else:
                        flash('无效的内容类型')
                        return redirect(url_for('index'))
                    
                    # 保存文件
                    file.save(save_path)
                    
                    # 重新加载内容
                    try:
                        if content_type == 'images':
                            self.content_manager._load_images()
                        elif content_type == 'texts':
                            self.content_manager._load_texts()
                    except Exception as e:
                        gesture_logger.log_error("Web管理后台", f"重新加载内容失败: {str(e)}")
                    
                    gesture_logger.log_web_admin_action("文件上传", f"{content_type}/{filename}")
                    flash(f'文件 {filename} 上传成功')
                else:
                    flash('不支持的文件类型')
                
                return redirect(url_for('index'))
                
            except Exception as e:
                gesture_logger.log_error("Web管理后台", f"文件上传异常: {str(e)}")
                flash(f'上传失败: {str(e)}')
                return redirect(url_for('index'))
        
        @self.app.route('/delete/<content_type>/<filename>')
        def delete_file(content_type, filename):
            """删除文件"""
            try:
                success = self.content_manager.remove_content_file(filename, content_type)
                
                if success:
                    flash(f'文件 {filename} 删除成功')
                    gesture_logger.log_web_admin_action("文件删除", f"{content_type}/{filename}")
                else:
                    flash(f'删除文件 {filename} 失败')
                
                return redirect(url_for('index'))
                
            except Exception as e:
                gesture_logger.log_error("Web管理后台", f"删除文件异常: {str(e)}")
                flash(f'删除失败: {str(e)}')
                return redirect(url_for('index'))
        
        @self.app.route('/api/status')
        def api_status():
            """API: 获取系统状态"""
            try:
                return jsonify({
                    'status': 'success',
                    'data': self.system_status
                })
            except Exception as e:
                gesture_logger.log_error("Web管理后台", f"获取状态异常: {str(e)}")
                return jsonify({
                    'status': 'error',
                    'message': str(e)
                }), 500
        
        @self.app.route('/api/gestures')
        def api_gestures():
            """API: 获取手势统计"""
            try:
                # 这里可以从日志文件或数据库读取手势统计
                return jsonify({
                    'status': 'success',
                    'data': {
                        'total_gestures': self.system_status['total_gestures'],
                        'last_gesture_time': self.system_status['last_gesture_time']
                    }
                })
            except Exception as e:
                gesture_logger.log_error("Web管理后台", f"获取手势统计异常: {str(e)}")
                return jsonify({
                    'status': 'error',
                    'message': str(e)
                }), 500
        
        @self.app.route('/api/content')
        def api_content():
            """API: 获取内容列表"""
            try:
                content_files = self._get_content_files()
                return jsonify({
                    'status': 'success',
                    'data': content_files
                })
            except Exception as e:
                gesture_logger.log_error("Web管理后台", f"获取内容列表异常: {str(e)}")
                return jsonify({
                    'status': 'error',
                    'message': str(e)
                }), 500
    
    def _get_content_files(self):
        """获取内容文件列表"""
        try:
            content_files = {
                'images': [],
                'texts': []
            }
            
            # 获取图片文件
            if os.path.exists(self.content_manager.images_dir):
                for filename in os.listdir(self.content_manager.images_dir):
                    if filename.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp')):
                        file_path = os.path.join(self.content_manager.images_dir, filename)
                        file_size = os.path.getsize(file_path)
                        file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                        
                        content_files['images'].append({
                            'filename': filename,
                            'size': file_size,
                            'modified': file_time.strftime('%Y-%m-%d %H:%M:%S')
                        })
            
            # 获取文本文件
            if os.path.exists(self.content_manager.texts_dir):
                for filename in os.listdir(self.content_manager.texts_dir):
                    if filename.lower().endswith(('.txt', '.json')):
                        file_path = os.path.join(self.content_manager.texts_dir, filename)
                        file_size = os.path.getsize(file_path)
                        file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                        
                        content_files['texts'].append({
                            'filename': filename,
                            'size': file_size,
                            'modified': file_time.strftime('%Y-%m-%d %H:%M:%S')
                        })
            
            return content_files
            
        except Exception as e:
            gesture_logger.log_error("Web管理后台", f"获取内容文件列表异常: {str(e)}")
            return {'images': [], 'texts': []}
    
    def update_system_status(self, component: str, status: bool):
        """
        更新系统状态
        
        Args:
            component (str): 组件名称
            status (bool): 状态
        """
        try:
            if component in self.system_status:
                self.system_status[component] = status
                gesture_logger.log_system_event("Web管理后台", f"更新{component}状态: {status}")
        except Exception as e:
            gesture_logger.log_error("Web管理后台", f"更新系统状态异常: {str(e)}")
    
    def record_gesture_event(self, gesture_type: str):
        """
        记录手势事件
        
        Args:
            gesture_type (str): 手势类型
        """
        try:
            self.system_status['total_gestures'] += 1
            self.system_status['last_gesture_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            gesture_logger.log_gesture_detected(gesture_type)
        except Exception as e:
            gesture_logger.log_error("Web管理后台", f"记录手势事件异常: {str(e)}")
    
    def start_server(self):
        """启动Web服务器"""
        try:
            gesture_logger.log_system_event("Web管理后台", f"启动Web服务器 {self.host}:{self.port}")
            self.app.run(host=self.host, port=self.port, debug=False, threaded=True)
        except Exception as e:
            gesture_logger.log_error("Web管理后台", f"启动Web服务器失败: {str(e)}")
            raise
    
    def start_server_thread(self):
        """在单独线程中启动Web服务器"""
        try:
            server_thread = threading.Thread(target=self.start_server, daemon=True)
            server_thread.start()
            gesture_logger.log_system_event("Web管理后台", "Web服务器线程启动")
        except Exception as e:
            gesture_logger.log_error("Web管理后台", f"启动Web服务器线程失败: {str(e)}")
            raise
