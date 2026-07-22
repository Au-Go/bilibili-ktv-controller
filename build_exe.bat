@echo off
chcp 65001 >nul
title Bilibili KTV Controller - 打包 EXE

echo.
echo ========================================
echo   Bilibili KTV Controller - 打包为 EXE
echo ========================================
echo.

REM 激活虚拟环境（如果存在）
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)

echo [1/3] 清理旧的构建文件...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
if exist "*.spec" del "*.spec"

echo [2/3] 开始打包（约2-3分钟）...
echo.

pyinstaller ^
    --onefile ^
    --name "BilibiliKTV-Controller" ^
    --icon "icon.ico" ^
    --add-data "templates;templates" ^
    --add-data "static;static" ^
    --add-data "app_simple.py;." ^
    --add-data "icon.ico;." ^
    --noconfirm ^
    gui.py

echo.
echo [3/3] 打包完成！
echo.
echo ========================================
echo   输出文件: dist\BilibiliKTV-Controller.exe
echo ========================================
echo.

if exist "dist\BilibiliKTV-Controller.exe" (
    echo [成功] EXE 文件已生成
    echo 文件大小:
    for %%A in (dist\BilibiliKTV-Controller.exe) do echo   %%~zA 字节
) else (
    echo [错误] 打包失败，请查看上方错误信息
)

echo.
pause
