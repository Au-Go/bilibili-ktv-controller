"""
Text Caster - 文本投送工具
允许手机或远程设备通过浏览器向Windows电脑发送文本
"""

import os
import sys
import json
import logging
from datetime import datetime
from pathlib import Path

import pyperclip
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv

# 尝试导入通知库（仅 Windows 可用）
try:
    from plyer import notification
    HAS_TOAST = True
except ImportError:
    HAS_TOAST = False
    print("[提示] plyer 未安装，系统通知功能不可用")

# 加载环境变量
load_dotenv()

# 配置
HOST = os.getenv('HOST', '0.0.0.0')
PORT = int(os.getenv('PORT', 5000))
DEBUG = os.getenv('DEBUG', 'false').lower() == 'true'
CLIPBOARD_AUTO = os.getenv('CLIPBOARD_AUTO', 'true').lower() == 'true'
NOTIFY_ENABLE = os.getenv('NOTIFY_ENABLE', 'true').lower() == 'true'
LOG_ENABLE = os.getenv('LOG_ENABLE', 'true').lower() == 'true'

# 创建 Flask 应用
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'text-caster-secret-key-change-me')

# 初始化 SocketIO（使用 threading 模式，兼容性更好）
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# 配置日志
log_dir = Path(__file__).parent / 'logs'
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'messages.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# 消息历史记录（内存中保留最近100条）
message_history = []
MAX_HISTORY = 100


def send_windows_notification(title: str, message: str):
    """发送 Windows 系统通知"""
    if not HAS_TOAST or not NOTIFY_ENABLE:
        return False
    try:
        # 截断过长的消息
        display_msg = message[:200] + '...' if len(message) > 200 else message
        notification.notify(
            title=title,
            message=display_msg,
            app_name="Text Caster",
            timeout=5
        )
        return True
    except Exception as e:
        logger.error(f"发送通知失败: {e}")
        return False


def copy_to_clipboard(text: str):
    """复制文本到剪贴板"""
    if not CLIPBOARD_AUTO:
        return False
    try:
        pyperclip.copy(text)
        return True
    except Exception as e:
        logger.error(f"复制到剪贴板失败: {e}")
        return False


def save_message_log(sender: str, message: str, ip: str):
    """保存消息到日志"""
    if not LOG_ENABLE:
        return
    try:
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'sender': sender,
            'message': message,
            'ip': ip
        }
        logger.info(f"[消息] 来自 {sender} ({ip}): {message[:100]}")
    except Exception as e:
        logger.error(f"保存日志失败: {e}")


# ============ 路由 ============

@app.route('/')
def index():
    """主页 - 发送消息界面"""
    return render_template('index.html')


@app.route('/history')
def history():
    """消息历史页面"""
    return render_template('history.html', messages=message_history)


@app.route('/api/send', methods=['POST'])
def api_send():
    """HTTP API - 发送消息"""
    data = request.get_json()
    if not data or 'message' not in data:
        return jsonify({'success': False, 'error': '消息内容不能为空'}), 400

    message = data['message'].strip()
    sender = data.get('sender', '匿名用户')
    if not message:
        return jsonify({'success': False, 'error': '消息内容不能为空'}), 400

    ip = request.remote_addr
    return _process_message(message, sender, ip, via_http=True)


@app.route('/api/history')
def api_history():
    """HTTP API - 获取历史消息"""
    return jsonify({'success': True, 'messages': message_history[-50:]})


@app.route('/api/clear', methods=['POST'])
def api_clear():
    """HTTP API - 清空历史"""
    message_history.clear()
    return jsonify({'success': True, 'message': '历史已清空'})


# ============ WebSocket 事件 ============

@socketio.on('connect')
def handle_connect():
    """客户端连接"""
    logger.info(f"客户端已连接: {request.sid}")
    emit('connected', {'message': '连接成功', 'history': message_history[-20:]})


@socketio.on('disconnect')
def handle_disconnect():
    """客户端断开"""
    logger.info(f"客户端已断开: {request.sid}")


@socketio.on('send_message')
def handle_send_message(data):
    """WebSocket - 发送消息"""
    message = data.get('message', '').strip()
    sender = data.get('sender', '匿名用户')
    if not message:
        emit('error', {'message': '消息内容不能为空'})
        return

    ip = request.remote_addr
    result = _process_message(message, sender, ip, via_http=False)

    if result['success']:
        emit('message_received', {
            'success': True,
            'message': message,
            'sender': sender,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }, broadcast=True)
    else:
        emit('error', {'message': result.get('error', '发送失败')})


def _process_message(message: str, sender: str, ip: str, via_http: bool = False):
    """处理收到的消息"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # 保存到历史
    msg_record = {
        'message': message,
        'sender': sender,
        'ip': ip,
        'timestamp': timestamp
    }
    message_history.append(msg_record)
    if len(message_history) > MAX_HISTORY:
        message_history.pop(0)

    # 保存日志
    save_message_log(sender, message, ip)

    # 复制到剪贴板
    clipboard_ok = copy_to_clipboard(message)

    # 发送系统通知
    title = f"📱 收到来自 {sender} 的消息"
    notify_ok = send_windows_notification(title, message)

    logger.info(f"消息处理完成 - 通知:{notify_ok}, 剪贴板:{clipboard_ok}")

    # 在终端显示消息列表
    print_message_list()

    result = {
        'success': True,
        'timestamp': timestamp,
        'clipboard': clipboard_ok,
        'notification': notify_ok
    }

    if via_http:
        return jsonify(result)
    return result


# ============ 启动 ============

def get_local_ip():
    """获取本机局域网IP"""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"


def print_message_list():
    """在终端打印消息列表"""
    print("\n" + "="*60)
    print("  📋 已收到的消息列表")
    print("="*60)
    if not message_history:
        print("  （暂无消息）")
    else:
        for i, msg in enumerate(message_history[-20:], 1):
            print(f"  [{i:2d}] {msg['timestamp']}")
            print(f"       👤 {msg['sender']} ({msg['ip']})")
            print(f"       📝 {msg['message'][:80]}{'...' if len(msg['message']) > 80 else ''}")
            print()
    print("="*60 + "\n")


if __name__ == '__main__':
    local_ip = get_local_ip()

    print("\n" + "="*60)
    print("  📱 Text Caster - 文本投送工具")
    print("="*60)
    print(f"\n  🌐 本机访问: http://127.0.0.1:{PORT}")
    print(f"  📱 局域网访问: http://{local_ip}:{PORT}")
    print(f"\n  📋 请在手机浏览器打开上面的局域网地址")
    print(f"  ⚙️  配置文件: .env")
    print(f"  📝 日志文件: logs/messages.log")
    print("="*60 + "\n")

    # 显示已有消息
    print_message_list()

    socketio.run(app, host=HOST, port=PORT, debug=DEBUG)
