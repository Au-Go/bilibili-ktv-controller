"""
Bilibili KTV Controller - GUI
不使用canvas布局，避免标签冲突
所有布局尺寸基于字号比例缩放
使用Yu Gothic字体支持中日英文
"""

import tkinter as tk
from tkinter import messagebox
import threading
import os
import sys
import re
import webbrowser
import ctypes
from ctypes import windll

# 主题色
COLORS = {
    'bg': '#F0F4F8',
    'primary': '#5BA4B5',
    'secondary': '#F4D03F',
    'accent': '#7EC8C8',
    'text': '#2C3E50',
    'white': '#FFFFFF',
    'light': '#E8F0F5',
    'success': '#27AE60',
    'danger': '#E74C3C',
}

LWA_COLORKEY = 0x00000001
WS_EX_LAYERED = 0x00080000
GWL_EXSTYLE = -20

# 字体设置（支持中日英文）
FONT_FAMILY = 'Yu Gothic'  # Windows自带，完美支持中日英文

# 布局比例（基于char_w的倍数）
NUM_CHARS = 2.5       # 序号区域字符数
SENDER_CHARS = 9.625  # 昵称显示区域字符数
GAP_CHARS = 0.6       # 昵称与歌曲名间距字符数
TEXT_CHARS = 24       # 歌曲名显示区域字符数
ICON_AREA_CHARS = 3.5 # 悬停图标区域字符数

# 滚动速度（像素/帧）
SENDER_SCROLL_SPEED = 1.8   # 昵称滚动速度
TEXT_SCROLL_SPEED = 3.4     # 歌曲名滚动速度


def extract_bilibili_url(text):
    patterns = [
        r'https?://b23\.tv/\S+',
        r'https?://www\.bilibili\.com/video/\S+',
    ]
    for p in patterns:
        m = re.search(p, text)
        if m:
            return m.group(0)
    return None


def calc_text_width(text, char_w):
    """计算文本实际显示宽度（中日文字符宽度x2）"""
    width = 0
    for ch in text:
        if ord(ch) > 0x2E80:
            width += char_w * 2
        else:
            width += char_w
    return width


class FloatingWindow:
    """透明浮窗"""

    def __init__(self):
        self.window = None
        self.canvas = None
        self.is_visible = False
        self.bg_color = '#010101'
        self.font_size = 10
        self.song_data = []
        self.scroll_offset = 0
        self.max_visible = 5
        self.hover_idx = -1
        self.scroll_positions = {}
        self.animation_running = False
        self._drag = {'x': 0, 'y': 0, 'active': False, 'start_x': 0, 'start_y': 0}
        self._last_geometry = None

    def create(self):
        if self.window:
            return
        self.window = tk.Toplevel()
        self.window.overrideredirect(True)
        self.window.attributes('-topmost', True)
        self.window.geometry("300x200+100+100")
        self.window.configure(bg=self.bg_color)

        self.window.update_idletasks()
        hwnd = windll.user32.GetParent(self.window.winfo_id())
        style = windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED)
        r = int(self.bg_color[1:3], 16)
        g = int(self.bg_color[3:5], 16)
        b = int(self.bg_color[5:7], 16)
        color_key = r + (g << 8) + (b << 16)
        windll.user32.SetLayeredWindowAttributes(hwnd, color_key, 0, LWA_COLORKEY)

        self.canvas = tk.Canvas(self.window, bg=self.bg_color, highlightthickness=0, bd=0)
        self.canvas.pack(fill='both', expand=True)

        self.canvas.bind('<ButtonPress-1>', self.press)
        self.canvas.bind('<B1-Motion>', self.drag)
        self.canvas.bind('<ButtonRelease-1>', self.release)
        self.canvas.bind('<Motion>', self.motion)
        self.canvas.bind('<Leave>', self.leave)
        self.canvas.bind('<MouseWheel>', self.on_scroll)

        self.window.withdraw()

    def show(self):
        if not self.window:
            self.create()
        self.window.deiconify()
        self.is_visible = True
        self.start_animation()

    def hide(self):
        if self.window:
            self.stop_animation()
            self.window.withdraw()
            self.is_visible = False

    def start_animation(self):
        self.animation_running = True
        self.animate()

    def stop_animation(self):
        self.animation_running = False

    def animate(self):
        """统一更新所有滚动位置"""
        if not self.animation_running:
            return

        for i in range(len(self.song_data)):
            # 歌曲名滚动
            key = i
            if key not in self.scroll_positions:
                self.scroll_positions[key] = 0
            self.scroll_positions[key] += TEXT_SCROLL_SPEED

            # 昵称滚动
            sender_key = i * 100
            if sender_key not in self.scroll_positions:
                self.scroll_positions[sender_key] = 0
            self.scroll_positions[sender_key] += SENDER_SCROLL_SPEED

        self.draw()
        self.window.after(30, self.animate)

    def press(self, event):
        self._drag['x'] = event.x_root
        self._drag['y'] = event.y_root
        self._drag['start_x'] = event.x_root
        self._drag['start_y'] = event.y_root
        self._drag['active'] = True

    def drag(self, event):
        if self._drag['active']:
            dx = event.x_root - self._drag['x']
            dy = event.y_root - self._drag['y']
            self.window.geometry(f"+{self.window.winfo_x()+dx}+{self.window.winfo_y()+dy}")
            self._drag['x'] = event.x_root
            self._drag['y'] = event.y_root
        self.update_hover(event.x, event.y)

    def release(self, event):
        dx = abs(event.x_root - self._drag['start_x'])
        dy = abs(event.y_root - self._drag['start_y'])
        self._drag['active'] = False
        if dx < 5 and dy < 5:
            self.click(event.x, event.y)

    def motion(self, event):
        self.update_hover(event.x, event.y)

    def leave(self, event):
        self.hover_idx = -1
        self.draw()

    def on_scroll(self, event):
        if len(self.song_data) <= self.max_visible:
            return
        if event.delta > 0:
            self.scroll_offset = max(0, self.scroll_offset - 1)
        else:
            self.scroll_offset = min(len(self.song_data) - self.max_visible, self.scroll_offset + 1)
        self.draw()

    def update_hover(self, x, y):
        old = self.hover_idx
        self.hover_idx = -1
        font_s = max(8, self.font_size)
        line_h = int(font_s * 2.0)
        start_y = int(font_s * 1.0) + int(font_s * 1.3 * 1.8) + 8
        for i in range(min(self.max_visible, len(self.song_data) - self.scroll_offset)):
            row_y = start_y + i * line_h
            if row_y - 4 <= y <= row_y + line_h - 6:
                self.hover_idx = i
                break
        if old != self.hover_idx:
            self.draw()

    def click(self, x, y):
        if self.hover_idx < 0:
            return
        real_idx = self.scroll_offset + self.hover_idx
        if real_idx < len(self.song_data):
            url = extract_bilibili_url(self.song_data[real_idx].get('text', ''))
            if url:
                webbrowser.open(url)

    def get_sender_display_text(self, sender, sender_w, char_w, scroll_pos):
        """计算昵称显示文本"""
        sender_actual_w = calc_text_width(sender, char_w)

        if sender_actual_w <= sender_w:
            display_text = ''
            for ch in sender:
                if calc_text_width(display_text + ch, char_w) > sender_w:
                    break
                display_text += ch
            return display_text

        total_sw = sender_actual_w + sender_w
        pos = scroll_pos % total_sw if total_sw > 0 else 0

        start_char = 0
        accumulated_w = 0
        for ci, ch in enumerate(sender):
            char_w_current = char_w * 2 if ord(ch) > 0x2E80 else char_w
            if accumulated_w + char_w_current > pos:
                start_char = ci
                break
            accumulated_w += char_w_current

        display_text = ''
        current_w = 0
        for ci in range(len(sender)):
            char_idx = (start_char + ci) % len(sender)
            ch = sender[char_idx]
            char_w_current = char_w * 2 if ord(ch) > 0x2E80 else char_w
            if current_w + char_w_current > sender_w:
                break
            display_text += ch
            current_w += char_w_current

        return display_text

    def get_text_display_text(self, text, text_w, char_w, scroll_pos):
        """计算歌曲名显示文本"""
        text_total_w = calc_text_width(text, char_w)

        if text_total_w <= text_w:
            return text

        total_text_w = text_total_w + text_w
        pos = scroll_pos % total_text_w if total_text_w > 0 else 0

        start_char = 0
        accumulated_w = 0
        for ci, ch in enumerate(text):
            char_w_current = char_w * 2 if ord(ch) > 0x2E80 else char_w
            if accumulated_w + char_w_current > pos:
                start_char = ci
                break
            accumulated_w += char_w_current

        display_text = ''
        current_w = 0
        for ci in range(len(text)):
            char_idx = (start_char + ci) % len(text)
            ch = text[char_idx]
            char_w_current = char_w * 2 if ord(ch) > 0x2E80 else char_w
            if current_w + char_w_current > text_w:
                break
            display_text += ch
            current_w += char_w_current

        return display_text

    def draw(self):
        if not self.canvas:
            return
        self.canvas.delete('all')
        songs = self.song_data
        visible = songs[self.scroll_offset:self.scroll_offset + self.max_visible]

        font_s = max(8, self.font_size)
        title_font = max(10, font_s + 2)
        small_font = max(7, font_s - 2)
        char_w = font_s * 0.7
        line_h = int(font_s * 2.0)
        title_h = int(title_font * 1.8)
        padding = int(font_s * 1.0)

        num_w = int(NUM_CHARS * char_w)
        sender_w = int(SENDER_CHARS * char_w)
        gap_w = int(GAP_CHARS * char_w)
        text_w = int(TEXT_CHARS * char_w)
        icon_w = int(ICON_AREA_CHARS * char_w)

        win_w = padding + num_w + sender_w + gap_w + text_w + padding + icon_w
        content_h = self.max_visible * line_h
        total_h = padding + title_h + content_h + padding

        new_geometry = f"{win_w}x{total_h}"
        if self._last_geometry != new_geometry:
            self.window.geometry(new_geometry)
            self._last_geometry = new_geometry

        # 使用Yu Gothic字体
        self.canvas.create_text(padding, padding + title_h // 2, text="🎵 点歌",
                                font=(FONT_FAMILY, title_font, 'bold'), fill='#F4D03F', anchor='w')

        song_right_x = padding + num_w + sender_w + gap_w + text_w
        if songs:
            self.canvas.create_text(song_right_x, padding + title_h // 2,
                                    text=f"{len(songs)}首", font=(FONT_FAMILY, small_font), fill='#888888', anchor='e')

        if not visible:
            self.canvas.create_text(win_w // 2, total_h // 2, text="暂无点歌",
                                    font=(FONT_FAMILY, font_s), fill='#666666')
            return

        y = padding + title_h + 8
        num_x = padding
        sender_x = padding + num_w
        song_x = sender_x + sender_w + gap_w

        for i, song in enumerate(visible):
            is_hover = (i == self.hover_idx)
            if is_hover:
                self.canvas.create_rectangle(2, y - 4, win_w - 2, y + line_h - 6, fill='#003366', outline='')

            real_idx = self.scroll_offset + i + 1
            self.canvas.create_text(num_x, y + line_h // 2 - 2, text=f"{real_idx}.",
                                    font=(FONT_FAMILY, font_s, 'bold'), fill='#F4D03F', anchor='w')

            sender = song['sender']
            sender_key = i * 100
            sender_scroll_pos = self.scroll_positions.get(sender_key, 0)
            display_sender = self.get_sender_display_text(sender, sender_w, char_w, sender_scroll_pos)

            self.canvas.create_text(sender_x, y + line_h // 2 - 2, text=display_sender,
                                    font=(FONT_FAMILY, font_s), fill='#7EC8C8', anchor='w')

            text = song['text']
            url = extract_bilibili_url(text)
            if url:
                text = text.replace(url, '').strip()
                if not text:
                    text = url

            text_scroll_pos = self.scroll_positions.get(i, 0)
            display_text = self.get_text_display_text(text, text_w, char_w, text_scroll_pos)

            color = '#00CCFF' if is_hover else 'white'
            self.canvas.create_text(song_x, y + line_h // 2 - 2, text=display_text,
                                    font=(FONT_FAMILY, font_s), fill=color, anchor='w')

            if is_hover:
                self.canvas.create_text(win_w - padding, y + line_h // 2 - 2, text="🔗",
                                        font=(FONT_FAMILY, small_font), fill='#00CCFF', anchor='e')
            y += line_h

    def set_font_size(self, size):
        self.font_size = size
        self.scroll_positions.clear()
        self._last_geometry = None
        self.draw()

    def update_list(self, songs):
        self.song_data = songs
        if self.scroll_offset > max(0, len(songs) - self.max_visible):
            self.scroll_offset = max(0, len(songs) - self.max_visible)
        for i in range(len(songs)):
            if i not in self.scroll_positions:
                self.scroll_positions[i] = 0
            if i * 100 not in self.scroll_positions:
                self.scroll_positions[i * 100] = 0
        self.draw()


class KTVGui:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Bilibili KTV Controller")
        self.root.geometry("800x450")
        self.root.resizable(False, False)
        self.root.configure(bg=COLORS['bg'])

        self.center_window()

        self.server_running = False
        self.server_thread = None
        self.app = None
        self.message_history = []
        self.floating = FloatingWindow()
        self.widgets = {}
        self.selected_index = None
        self._pw_editing = False
        self._pw_hidden = True
        self._current_pw = "123456"
        self._url = None

        self.build_ui()

    def center_window(self):
        self.root.update_idletasks()
        w, h = 800, 450
        x = (self.root.winfo_screenwidth() // 2) - (w // 2)
        y = (self.root.winfo_screenheight() // 2) - (h // 2)
        self.root.geometry(f'{w}x{h}+{x}+{y}')

    def build_ui(self):
        left = tk.Frame(self.root, bg='white', width=260)
        left.pack(side='left', fill='y', padx=(10, 0), pady=10)
        left.pack_propagate(False)

        tk.Label(left, text="🌻 Bilibili KTV", font=(FONT_FAMILY, 14, 'bold'),
                bg='white', fg=COLORS['primary']).pack(pady=(15, 5))

        self.widgets['status'] = tk.Label(left, text="● 未启动", font=(FONT_FAMILY, 9),
                                          bg='white', fg=COLORS['danger'])
        self.widgets['status'].pack(anchor='w', padx=15)

        tk.Label(left, text="🔗 访问地址", font=(FONT_FAMILY, 9, 'bold'),
                bg='white', fg=COLORS['text']).pack(anchor='w', padx=15, pady=(10, 5))

        self.widgets['lan_btn'] = tk.Button(left, text="📋 启动后显示", font=(FONT_FAMILY, 9),
                                            relief='flat', bg=COLORS['light'], fg=COLORS['primary'])
        self.widgets['lan_btn'].pack(fill='x', padx=15, pady=(0, 5))

        tk.Label(left, text="🔒 访问密码", font=(FONT_FAMILY, 9, 'bold'),
                bg='white', fg=COLORS['text']).pack(anchor='w', padx=15, pady=(10, 5))

        pw_row = tk.Frame(left, bg='white')
        pw_row.pack(fill='x', padx=15, pady=(0, 5))

        self.widgets['pw_var'] = tk.StringVar(value=self._current_pw)
        self.widgets['pw_entry'] = tk.Entry(pw_row, textvariable=self.widgets['pw_var'],
                                            font=(FONT_FAMILY, 11), width=10, relief='sunken',
                                            bg='white', fg='black', show='*', state='readonly')
        self.widgets['pw_entry'].pack(side='left')

        self.widgets['pw_show_btn'] = tk.Button(pw_row, text="👁", font=(FONT_FAMILY, 9),
                                                relief='flat', bg=COLORS['light'],
                                                command=self.toggle_pw_show, width=2)
        self.widgets['pw_show_btn'].pack(side='left', padx=2)

        self.widgets['pw_edit_btn'] = tk.Button(pw_row, text="✏️", font=(FONT_FAMILY, 9),
                                                relief='flat', bg=COLORS['light'],
                                                command=self.toggle_pw_edit, width=2)
        self.widgets['pw_edit_btn'].pack(side='left', padx=2)

        tk.Label(left, text="🔤 浮窗字号", font=(FONT_FAMILY, 9, 'bold'),
                bg='white', fg=COLORS['text']).pack(anchor='w', padx=15, pady=(10, 5))

        self.widgets['font_scale'] = tk.Scale(left, from_=8, to=50, orient='horizontal', length=180,
                                              bg='white', highlightthickness=0, command=self.on_font)
        self.widgets['font_scale'].set(10)
        self.widgets['font_scale'].pack(fill='x', padx=15, pady=(0, 5))

        self.widgets['start'] = tk.Button(left, text="▶ 启动服务", font=(FONT_FAMILY, 11, 'bold'),
                                          fg='white', bg=COLORS['success'], relief='flat',
                                          command=self.toggle_server)
        self.widgets['start'].pack(fill='x', padx=15, pady=(10, 5))

        self.widgets['float'] = tk.Button(left, text="📌 显示浮窗", font=(FONT_FAMILY, 9),
                                          fg=COLORS['primary'], bg=COLORS['light'], relief='flat',
                                          command=self.toggle_float)
        self.widgets['float'].pack(fill='x', padx=15, pady=(0, 10))

        right = tk.Frame(self.root, bg='white')
        right.pack(side='left', fill='both', expand=True, padx=(10, 10), pady=10)

        tk.Label(right, text="🎵 点歌列表", font=(FONT_FAMILY, 11, 'bold'),
                bg='white', fg=COLORS['text']).pack(anchor='w', padx=10, pady=(10, 5))

        list_frame = tk.Frame(right, bg='white')
        list_frame.pack(fill='both', expand=True, padx=10, pady=(0, 5))

        self.widgets['list'] = tk.Listbox(list_frame, font=(FONT_FAMILY, 9), relief='flat',
                                          bg=COLORS['light'], selectbackground=COLORS['accent'],
                                          selectforeground='white', activestyle='none')
        self.widgets['list'].pack(side='left', fill='both', expand=True)

        sb = tk.Scrollbar(list_frame, command=self.widgets['list'].yview)
        sb.pack(side='right', fill='y')
        self.widgets['list'].config(yscrollcommand=sb.set)
        self.widgets['list'].bind('<<ListboxSelect>>', self.on_select)
        self.widgets['list'].bind('<Double-Button-1>', self.on_dbl)

        bf = tk.Frame(right, bg='white')
        bf.pack(fill='x', padx=10, pady=(0, 5))

        self.widgets['up'] = tk.Button(bf, text="⬆", font=(FONT_FAMILY, 10), relief='flat',
                                       bg=COLORS['light'], width=3, command=self.move_up, state='disabled')
        self.widgets['up'].pack(side='left', padx=2)

        self.widgets['down'] = tk.Button(bf, text="⬇", font=(FONT_FAMILY, 10), relief='flat',
                                         bg=COLORS['light'], width=3, command=self.move_down, state='disabled')
        self.widgets['down'].pack(side='left', padx=2)

        self.widgets['del'] = tk.Button(bf, text="🗑", font=(FONT_FAMILY, 10), relief='flat',
                                        bg='#FFE4E4', width=3, command=self.delete_sel, state='disabled')
        self.widgets['del'].pack(side='left', padx=2)

        tk.Button(bf, text="清空", font=(FONT_FAMILY, 8), relief='flat', bg='#FFE4E4',
                  command=self.clear_all).pack(side='left', padx=8)

        self.widgets['stats'] = tk.Label(right, text=f"共 {len(self.message_history)} 首",
                                         font=(FONT_FAMILY, 8), bg='white', fg='#666666', anchor='w')
        self.widgets['stats'].pack(fill='x', padx=10, pady=(0, 5))

    def toggle_pw_show(self):
        self._pw_hidden = not self._pw_hidden
        self.widgets['pw_entry'].config(show='' if not self._pw_hidden else '*')
        self.widgets['pw_show_btn'].config(text='🙈' if not self._pw_hidden else '👁')

    def toggle_pw_edit(self):
        if self.server_running:
            self.toast("⚠️ 服务运行中，无法修改密码")
            return
        self._pw_editing = not self._pw_editing
        if self._pw_editing:
            self.widgets['pw_entry'].config(state='normal')
            self.widgets['pw_edit_btn'].config(text='✅')
            self.widgets['pw_entry'].focus_set()
        else:
            new_pw = self.widgets['pw_var'].get().strip()
            if new_pw:
                self._current_pw = new_pw
            else:
                self.widgets['pw_var'].set(self._current_pw)
            self.widgets['pw_entry'].config(state='readonly')
            self.widgets['pw_edit_btn'].config(text='✏️')

    def on_font(self, val):
        self.floating.set_font_size(int(val))

    def on_select(self, event):
        lb = self.widgets['list']
        sel = lb.curselection()
        if sel and sel[0] < len(self.message_history):
            self.selected_index = sel[0]
            for k in ['up', 'down', 'del']:
                self.widgets[k].config(state='normal')
        else:
            self.selected_index = None
            for k in ['up', 'down', 'del']:
                self.widgets[k].config(state='disabled')

    def on_dbl(self, event):
        lb = self.widgets['list']
        sel = lb.curselection()
        if sel and sel[0] < len(self.message_history):
            url = extract_bilibili_url(self.message_history[sel[0]].get('text', ''))
            if url:
                webbrowser.open(url)
                self.toast("🔗 打开链接...")

    def refresh_list(self):
        lb = self.widgets['list']
        lb.delete(0, tk.END)
        try:
            import app_simple
            self.message_history = app_simple.message_history
        except:
            pass
        if not self.message_history:
            lb.insert(0, "暂无点歌记录")
            lb.itemconfig(0, fg='#999999')
        else:
            for i, msg in enumerate(self.message_history, 1):
                url = extract_bilibili_url(msg.get('text', ''))
                prefix = "🔗" if url else "  "
                lb.insert(tk.END, f"{prefix} {i}. {msg['sender']}: {msg['text'][:30]}")
                lb.itemconfig(i - 1, fg='#0066CC' if url else COLORS['text'])
        self.widgets['stats'].config(text=f"共 {len(self.message_history)} 首")

    def move_up(self):
        if self.selected_index is None or self.selected_index == 0:
            return
        i = self.selected_index
        self.message_history[i], self.message_history[i-1] = self.message_history[i-1], self.message_history[i]
        self.refresh_list()
        self.widgets['list'].selection_set(i - 1)
        self.selected_index = i - 1
        self.floating.update_list(self.message_history)

    def move_down(self):
        if self.selected_index is None or self.selected_index >= len(self.message_history) - 1:
            return
        i = self.selected_index
        self.message_history[i], self.message_history[i+1] = self.message_history[i+1], self.message_history[i]
        self.refresh_list()
        self.widgets['list'].selection_set(i + 1)
        self.selected_index = i + 1
        self.floating.update_list(self.message_history)

    def delete_sel(self):
        if self.selected_index is None:
            return
        del self.message_history[self.selected_index]
        self.refresh_list()
        self.selected_index = None
        for k in ['up', 'down', 'del']:
            self.widgets[k].config(state='disabled')
        self.floating.update_list(self.message_history)

    def clear_all(self):
        if messagebox.askyesno("确认", "清空所有记录？"):
            self.message_history.clear()
            try:
                import app_simple
                app_simple.message_history.clear()
            except:
                pass
            self.refresh_list()
            self.selected_index = None
            for k in ['up', 'down', 'del']:
                self.widgets[k].config(state='disabled')
            self.floating.update_list([])

    def toggle_float(self):
        if self.floating.is_visible:
            self.floating.hide()
            self.widgets['float'].config(text="📌 显示浮窗")
        else:
            self.floating.show()
            self.floating.update_list(self.message_history)
            self.widgets['float'].config(text="📌 隐藏浮窗")

    def toggle_server(self):
        if self.server_running:
            self.stop_server()
        else:
            self.start_server()

    def start_server(self):
        try:
            pw = self.widgets['pw_var'].get().strip()
            self.save_env(pw)
            import app_simple
            app_simple.ACCESS_PASSWORD = pw

            self.server_running = True
            self.widgets['start'].config(text="⏹ 停止服务", bg=COLORS['danger'])
            self.widgets['status'].config(text="● 运行中", fg=COLORS['success'])

            import socket
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                ip = s.getsockname()[0]
                s.close()
            except:
                ip = "127.0.0.1"

            self._url = f"http://{ip}:5000"
            self.widgets['lan_btn'].config(text=f"📋 {self._url}", command=lambda: self.copy(self._url))
            self.widgets['pw_entry'].config(state='disabled')
            self.widgets['pw_edit_btn'].config(state='disabled')

            self.server_thread = threading.Thread(target=self.run_server, daemon=True)
            self.server_thread.start()
            self.update_loop()

            self.floating.show()
            self.widgets['float'].config(text="📌 隐藏浮窗")
            self.toast("🚀 服务已启动")
        except Exception as e:
            messagebox.showerror("启动错误", str(e))

    def stop_server(self):
        self.server_running = False
        self.widgets['start'].config(text="▶ 启动服务", bg=COLORS['success'])
        self.widgets['status'].config(text="● 已停止", fg=COLORS['danger'])
        self.widgets['lan_btn'].config(text="📋 启动后显示", command=None)
        self.widgets['pw_entry'].config(state='readonly')
        self.widgets['pw_edit_btn'].config(state='normal')
        self.floating.hide()
        self.widgets['float'].config(text="📌 显示浮窗")
        self.message_history.clear()
        self.refresh_list()
        self.toast("⏹ 已停止")
        os._exit(0)

    def run_server(self):
        try:
            import app_simple
            app_simple.app.run(host='0.0.0.0', port=app_simple.PORT, debug=False, use_reloader=False)
        except Exception as e:
            messagebox.showerror("错误", str(e))
            self.stop_server()

    def update_loop(self):
        if not self.server_running:
            return
        try:
            import app_simple
            self.message_history = app_simple.message_history
        except:
            pass
        self.refresh_list()
        self.floating.update_list(self.message_history)
        self.root.after(1000, self.update_loop)

    def copy(self, url):
        self.root.clipboard_clear()
        self.root.clipboard_append(url)
        self.toast("✅ 已复制")

    def toast(self, msg, dur=1500):
        t = tk.Toplevel(self.root)
        t.overrideredirect(True)
        t.geometry(f"+{self.root.winfo_x()+250}+{self.root.winfo_y()+400}")
        tk.Label(t, text=msg, font=(FONT_FAMILY, 9), bg='#333', fg='white', padx=10, pady=5).pack()
        self.root.after(dur, t.destroy)

    def save_env(self, pw):
        path = os.path.join(os.path.dirname(__file__), '.env')
        try:
            if os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                for i, line in enumerate(lines):
                    if line.startswith('ACCESS_PASSWORD='):
                        lines[i] = f'ACCESS_PASSWORD={pw}\n'
                        break
                with open(path, 'w', encoding='utf-8') as f:
                    f.writelines(lines)
        except:
            pass

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    gui = KTVGui()
    gui.run()
