"""
Bilibili KTV Controller - 投屏点歌工具
用户通过发送B站链接完成KTV点歌
"""

import os
import sys
import logging
from datetime import datetime
from pathlib import Path

import pyperclip
from flask import Flask, render_template, request, jsonify, redirect, url_for
from dotenv import load_dotenv

# 尝试导入通知库
try:
    from plyer import notification
    HAS_TOAST = True
except:
    HAS_TOAST = False

# 加载环境变量
load_dotenv()

# 配置
HOST = os.getenv('HOST', '0.0.0.0')
PORT = int(os.getenv('PORT', 5000))
CLIPBOARD_AUTO = os.getenv('CLIPBOARD_AUTO', 'true').lower() == 'true'
NOTIFY_ENABLE = os.getenv('NOTIFY_ENABLE', 'true').lower() == 'true'
ACCESS_PASSWORD = os.getenv('ACCESS_PASSWORD', '')  # 空字符串表示不需要密码

# 创建 Flask 应用
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'bilibili-ktv-secret-key')

# 配置日志
log_dir = Path(__file__).parent / 'logs'
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'messages.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# 消息历史
message_history = []
MAX_HISTORY = 100


def check_password_required():
    """检查是否需要密码"""
    return bool(ACCESS_PASSWORD)


def verify_password(password):
    """验证密码"""
    return password == ACCESS_PASSWORD


def is_authenticated():
    """检查当前会话是否已认证（密码更改后自动失效）"""
    from flask import session
    if not session.get('authenticated', False):
        return False
    # 检查会话中的密码是否与当前密码一致
    session_password = session.get('password', '')
    return session_password == ACCESS_PASSWORD


def require_auth(f):
    """认证装饰器"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if check_password_required() and not is_authenticated():
            return redirect('/login')
        return f(*args, **kwargs)
    return decorated


def send_notification(title, message):
    """发送系统通知"""
    if not HAS_TOAST or not NOTIFY_ENABLE:
        return False
    try:
        notification.notify(
            title=title,
            message=message[:200],
            app_name="Text Caster",
            timeout=5
        )
        return True
    except:
        return False


def copy_to_clipboard(text):
    """复制到剪贴板"""
    if not CLIPBOARD_AUTO:
        return False
    try:
        pyperclip.copy(text)
        return True
    except:
        return False


def print_message_list():
    """打印消息列表"""
    print("\n" + "="*50)
    print("  🎵 点歌列表:")
    print("="*50)
    for i, msg in enumerate(message_history[-10:], 1):
        print(f"  [{i}] {msg['time']} | {msg['sender']}")
        print(f"      {msg['text'][:60]}...")
    print("="*50 + "\n")


@app.route('/login', methods=['GET', 'POST'])
def login():
    from flask import session
    error = None
    if request.method == 'POST':
        password = request.form.get('password', '')
        if verify_password(password):
            session['authenticated'] = True
            session['password'] = password  # 存储密码用于验证
            return redirect('/')
        else:
            error = '密码错误'
    return render_template('login.html', error=error, need_password=check_password_required())


@app.route('/')
@require_auth
def index():
    return render_template('index.html', show_password_hint=check_password_required())


@app.route('/send', methods=['POST'])
@require_auth
def send():
    message = request.form.get('message', '').strip()
    sender = request.form.get('sender', '匿名').strip()

    if not message:
        return redirect(url_for('index'))

    # 保存消息
    msg = {
        'text': message,
        'sender': sender,
        'ip': request.remote_addr,
        'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    message_history.append(msg)

    # 打印到终端
    print_message_list()

    # 通知和剪贴板
    send_notification(f"🎤 新点歌 - {sender}", message)
    copy_to_clipboard(message)

    logger.info(f"点歌: [{sender}] {message[:50]}")

    return redirect(url_for('index'))


@app.route('/api/send', methods=['POST'])
def api_send():
    """API 方式发送"""
    data = request.get_json()
    if not data or 'message' not in data:
        return jsonify({'error': '缺少 message'}), 400

    message = data['message'].strip()
    sender = data.get('sender', '匿名')

    msg = {
        'text': message,
        'sender': sender,
        'ip': request.remote_addr,
        'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    message_history.append(msg)
    print_message_list()

    send_notification(f"🎤 新点歌 - {sender}", message)
    copy_to_clipboard(message)

    return jsonify({'success': True, 'time': msg['time']})


@app.route('/history')
@require_auth
def history():
    return render_template('history.html', messages=reversed(message_history))


def get_local_ip():
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"


if __name__ == '__main__':
    # 直接启动服务器（由GUI调用）
    app.run(host=HOST, port=PORT, debug=False)
