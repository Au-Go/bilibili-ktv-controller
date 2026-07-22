/**
 * Text Caster - 前端逻辑
 */

// DOM 元素
const statusEl = document.getElementById('status');
const messageInput = document.getElementById('message');
const senderInput = document.getElementById('sender');
const sendBtn = document.getElementById('sendBtn');
const pasteBtn = document.getElementById('pasteBtn');
const clearBtn = document.getElementById('clearBtn');
const charCount = document.getElementById('charCount');
const historyList = document.getElementById('historyList');
const toast = document.getElementById('toast');

// 状态
let socket = null;
let isConnected = false;

// ============ 初始化 ============

document.addEventListener('DOMContentLoaded', () => {
    initSocket();
    initEventListeners();
    loadHistory();
});

// ============ WebSocket 连接 ============

function initSocket() {
    socket = io();

    socket.on('connect', () => {
        isConnected = true;
        updateStatus('connected', '已连接');
        sendBtn.disabled = false;
    });

    socket.on('disconnect', () => {
        isConnected = false;
        updateStatus('error', '已断开');
        sendBtn.disabled = true;
    });

    socket.on('connected', (data) => {
        console.log('连接成功:', data);
        if (data.history && data.history.length > 0) {
            renderHistory(data.history.reverse());
        }
    });

    socket.on('message_received', (data) => {
        console.log('收到消息:', data);
        addHistoryItem(data);
        showToast('success', '✅ 消息已发送');
    });

    socket.on('error', (data) => {
        console.error('错误:', data);
        showToast('error', '❌ ' + data.message);
    });

    socket.on('connect_error', () => {
        updateStatus('error', '连接失败');
    });
}

// ============ 事件监听 ============

function initEventListeners() {
    // 消息输入
    messageInput.addEventListener('input', () => {
        const len = messageInput.value.length;
        charCount.textContent = len;
        sendBtn.disabled = len === 0 || !isConnected;
    });

    // 发送按钮
    sendBtn.addEventListener('click', sendMessage);

    // 粘贴按钮
    pasteBtn.addEventListener('click', pasteFromClipboard);

    // 清空按钮
    clearBtn.addEventListener('click', clearMessage);

    // Ctrl+Enter 发送
    messageInput.addEventListener('keydown', (e) => {
        if (e.ctrlKey && e.key === 'Enter') {
            e.preventDefault();
            sendMessage();
        }
    });
}

// ============ 核心功能 ============

async function sendMessage() {
    const message = messageInput.value.trim();
    if (!message) {
        showToast('error', '❌ 请输入消息内容');
        return;
    }

    const sender = senderInput.value.trim() || '匿名用户';

    // UI 状态
    sendBtn.classList.add('sending');
    sendBtn.disabled = true;

    try {
        // 优先使用 WebSocket
        if (isConnected) {
            socket.emit('send_message', {
                message: message,
                sender: sender
            });
        } else {
            // 降级到 HTTP
            const response = await fetch('/api/send', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message, sender })
            });

            const data = await response.json();
            if (data.success) {
                showToast('success', '✅ 消息已发送');
                addHistoryItem({
                    message: message,
                    sender: sender,
                    timestamp: new Date().toLocaleString('zh-CN')
                });
            } else {
                showToast('error', '❌ ' + (data.error || '发送失败'));
            }
        }
    } catch (err) {
        console.error('发送失败:', err);
        showToast('error', '❌ 发送失败，请重试');
    } finally {
        sendBtn.classList.remove('sending');
        sendBtn.disabled = false;
    }
}

async function pasteFromClipboard() {
    try {
        const text = await navigator.clipboard.readText();
        if (text) {
            messageInput.value = text;
            messageInput.dispatchEvent(new Event('input'));
            showToast('success', '📋 已粘贴');
        }
    } catch (err) {
        // 降级方案
        messageInput.focus();
        document.execCommand('paste');
        showToast('error', '⚠️ 请手动粘贴 (Ctrl+V)');
    }
}

function clearMessage() {
    messageInput.value = '';
    charCount.textContent = '0';
    sendBtn.disabled = true;
}

// ============ 历史记录 ============

async function loadHistory() {
    try {
        const response = await fetch('/api/history');
        const data = await response.json();
        if (data.success && data.messages.length > 0) {
            renderHistory(data.messages.reverse());
        }
    } catch (err) {
        console.error('加载历史失败:', err);
    }
}

function renderHistory(messages) {
    historyList.innerHTML = '';
    messages.forEach(msg => addHistoryItem(msg, false));
}

function addHistoryItem(msg, animate = true) {
    // 移除空提示
    const emptyHint = historyList.querySelector('.empty-hint');
    if (emptyHint) emptyHint.remove();

    const item = document.createElement('div');
    item.className = 'history-item';
    if (!animate) item.style.animation = 'none';

    item.innerHTML = `
        <div class="history-header">
            <span class="history-sender">${escapeHtml(msg.sender)}</span>
            <span class="history-time">${msg.timestamp}</span>
        </div>
        <div class="history-message">${escapeHtml(msg.message)}</div>
    `;

    historyList.insertBefore(item, historyList.firstChild);

    // 限制显示数量
    while (historyList.children.length > 50) {
        historyList.removeChild(historyList.lastChild);
    }
}

// ============ UI 辅助 ============

function updateStatus(state, text) {
    statusEl.className = 'status ' + state;
    statusEl.querySelector('.status-text').textContent = text;
}

function showToast(type, message) {
    toast.className = 'toast ' + type;
    toast.querySelector('.toast-icon') && (toast.querySelector('.toast-icon').textContent = '');
    toast.querySelector('.toast-message').textContent = message;
    toast.classList.add('show');

    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
