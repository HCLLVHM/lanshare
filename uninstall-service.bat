@echo off
setlocal
net session >nul 2>&1
if errorlevel 1 (
  echo [!] 请右键“以管理员身份运行”。
  pause & exit /b 1
)
sc.exe stop LanShare >nul 2>&1
sc.exe delete LanShare >nul 2>&1
echo [OK] LanShare 服务已停止并删除；data 目录保留。
pause
