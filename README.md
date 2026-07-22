# 🎤 Bilibili KTV Controller

一个用于KTV场景的B站视频投屏点歌工具。用户可以通过手机浏览器发送B站链接，电脑端会自动显示透明浮窗并播放视频。
本项目所有东西都是使用Claude code+xiaomi mimo-v2.5模型制作的，使用方法https://www.bilibili.com/video/BV1G9gy63EgV

## ✨ 功能特点

- 🎵 **透明浮窗显示** - 桌面显示可拖拽的透明浮窗，展示点歌列表
- 📱 **手机点歌** - 手机浏览器访问即可发送B站链接
- 🔄 **自动滚动** - 歌曲名和昵称超长时自动滚动显示
- 🎯 **点击播放** - 鼠标悬停点击链接可直接打开视频
- 🔒 **密码保护** - 支持访问密码设置
- 📊 **字号调节** - 浮窗字号可自由调节
- 🌐 **中日文支持** - 使用Yu Gothic字体完美支持中日英文

## 🚀 快速开始

### 方式一：直接运行 EXE（推荐）

1. 在 [Releases](https://github.com/your-username/bilibili-ktv-controller/releases) 页面下载最新的 `BilibiliKTV-Controller.exe`
2. 双击运行
3. 启动后在手机浏览器访问显示的地址

### 方式二：从源码运行

```bash
# 克隆项目
git clone https://github.com/your-username/bilibili-ktv-controller.git
cd bilibili-ktv-controller/text-caster

# 创建虚拟环境
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# 安装依赖
pip install -r requirements.txt

# 启动程序
python gui.py
```

## 📖 使用说明

### 启动服务

1. 运行程序后，点击「启动服务」按钮
2. 程序会显示局域网访问地址（如 `http://192.168.1.100:5000`）
3. 可设置访问密码保护

### 手机点歌

1. 确保手机和电脑在同一局域网
2. 手机浏览器访问显示的地址
3. 输入昵称和B站视频链接
4. 点击发送

### 浮窗操作

- **拖拽移动** - 按住浮窗任意位置拖动
- **鼠标悬停** - 显示链接图标
- **点击链接** - 在浏览器中打开视频
- **滚轮滚动** - 当歌曲数超过5首时可滚动列表
- **字号调节** - 在主界面调整浮窗字号

## ⚙️ 配置说明

编辑 `.env` 文件进行配置：

```env
# 服务器配置
HOST=0.0.0.0
PORT=5000

# 访问密码
ACCESS_PASSWORD=123456

# 功能开关
CLIPBOARD_AUTO=true
NOTIFY_ENABLE=true
```

## 📁 项目结构

```
bilibili-ktv-controller/
├── README.md              # 项目说明
├── .gitignore            # Git忽略文件
└── text-caster/
    ├── gui.py            # 主程序（GUI界面）
    ├── app_simple.py     # Flask服务器
    ├── app.py            # 完整版服务器（含WebSocket）
    ├── requirements.txt  # Python依赖
    ├── .env.example      # 配置示例
    ├── start.bat         # Windows启动脚本
    ├── build_exe.bat     # 打包脚本
    ├── templates/        # HTML模板
    └── static/           # 静态资源
```

## 🔧 技术栈

- **后端**: Python Flask + Flask-SocketIO
- **前端**: HTML5 + CSS3 + JavaScript
- **GUI**: Tkinter（透明浮窗）
- **字体**: Yu Gothic（支持中日英文）

## 📦 打包 EXE

```bash
# 安装 PyInstaller
pip install pyinstaller

# 打包
cd text-caster
pyinstaller --onefile --name "BilibiliKTV-Controller" --add-data "templates;templates" --add-data "static;static" --add-data "app_simple.py;." gui.py
```

## ❓ 常见问题

### 手机无法访问？
- 确保手机和电脑在同一局域网
- 检查 Windows 防火墙是否放行 5000 端口
- 尝试关闭防火墙测试

### 浮窗不显示？
- 检查是否已启动服务
- 尝试点击「显示浮窗」按钮

### 字体显示异常？
- 确保系统已安装 Yu Gothic 字体
- Windows 10/11 通常已预装

## 📄 许可证

MIT License

## 🙏 致谢

- [Bilibili](https://www.bilibili.com) - 提供视频内容
- [Flask](https://flask.palletsprojects.com) - Web框架
- [Tkinter](https://docs.python.org/3/library/tkinter.html) - GUI库
