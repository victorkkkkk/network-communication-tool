@echo off
title 网络通信工具 - 一键安装
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo   ╔══════════════════════════════════╗
echo   ║    网络通信工具 - 一键安装      ║
echo   ║    TCP / UDP 网络通信应用       ║
echo   ╚══════════════════════════════════╝
echo.

:: 检查管理员权限
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo   [!] 需要管理员权限，正在请求...
    powershell -Command "Start-Process '%~f0' -Verb RunAs"
    exit /b
)

set "APP_DIR=%ProgramFiles%\网络通信工具"
set "DESKTOP=%USERPROFILE%\Desktop"
set "DESKTOP_PUBLIC=%PUBLIC%\Desktop"

echo   [1/3] 安装程序到 %APP_DIR%...
if not exist "%APP_DIR%" mkdir "%APP_DIR%"
copy /y "%~dp0网络通信工具.exe" "%APP_DIR%\网络通信工具.exe" >nul 2>&1
if %errorlevel% neq 0 (
    echo   [X] 安装失败，请关闭其他程序后重试
    pause
    exit /b 1
)
echo        已复制到 %APP_DIR%

echo   [2/3] 创建桌面快捷方式...
powershell -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('%DESKTOP%\网络通信工具.lnk'); $s.TargetPath = '%APP_DIR%\网络通信工具.exe'; $s.WorkingDirectory = '%APP_DIR%'; $s.Description = 'TCP/UDP 网络通信工具'; $s.Save()" >nul 2>&1
echo        桌面快捷方式已创建

echo   [3/3] 创建开始菜单...
powershell -Command "$ws = New-Object -ComObject WScript.Shell; $start = $ws.SpecialFolders('Programs') + '\网络通信工具'; New-Item -Path $start -ItemType Directory -Force >nul; $s = $ws.CreateShortcut(\"$start\网络通信工具.lnk\"); $s.TargetPath = '%APP_DIR%\网络通信工具.exe'; $s.WorkingDirectory = '%APP_DIR%'; $s.Description = 'TCP/UDP 网络通信工具'; $s.Save(); $s2 = $ws.CreateShortcut(\"$start\卸载.lnk\"); $s2.TargetPath = '%APP_DIR%\卸载.bat'; $s2.WorkingDirectory = '%APP_DIR%'; $s2.Save()" >nul 2>&1
echo        开始菜单已创建

:: 创建卸载脚本
echo @echo off > "%APP_DIR%\卸载.bat"
echo chcp 65001 ^>nul >> "%APP_DIR%\卸载.bat"
echo echo 正在卸载网络通信工具... >> "%APP_DIR%\卸载.bat"
echo taskkill /f /im 网络通信工具.exe ^>nul 2^>^&1 >> "%APP_DIR%\卸载.bat"
echo del /q "%%USERPROFILE%%\Desktop\网络通信工具.lnk" ^>nul 2^>^&1 >> "%APP_DIR%\卸载.bat"
echo rmdir /s /q "%%ProgramFiles%%\网络通信工具" ^>nul 2^>^&1 >> "%APP_DIR%\卸载.bat"
echo powershell -Command "$ws = New-Object -ComObject WScript.Shell; $start = $ws.SpecialFolders('Programs') + '\网络通信工具'; Remove-Item -Path $start -Recurse -Force -ErrorAction SilentlyContinue" ^>nul 2^>^&1 >> "%APP_DIR%\卸载.bat"
echo echo 卸载完成！ >> "%APP_DIR%\卸载.bat"
echo pause >> "%APP_DIR%\卸载.bat"

echo.
echo   ╔══════════════════════════════════╗
echo   ║  安装完成！                     ║
echo   ║  双击桌面「网络通信工具」即可使用 ║
echo   ╚══════════════════════════════════╝
echo.
echo   按任意键退出...
pause >nul
