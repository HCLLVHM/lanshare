@echo off
setlocal
cd /d "%~dp0"
net session >nul 2>&1
if errorlevel 1 (
  echo [!] 请右键“以管理员身份运行”。
  pause & exit /b 1
)
set DATA=%~dp0data
set LOG=%DATA%\server.log
if not exist "%DATA%" mkdir "%DATA%"
sc.exe query LanShare >nul 2>&1
if not errorlevel 1 (
  echo [!] 服务 LanShare 已存在，请先运行 uninstall-service.bat。
  pause & exit /b 1
)
sc.exe create LanShare binPath= "\"%~dp0LanShare.exe\" --server --data-dir \"%DATA%\" --log-file \"%LOG%\" --port 8765" start= auto DisplayName= "LanShare 局域网共享"
sc.exe description LanShare "LanShare 局域网文件共享（无界面服务，配置与数据在 data 目录）"
sc.exe failure LanShare reset= 86400 actions= restart/5000/restart/10000/restart/30000
sc.exe start LanShare
echo.
echo [OK] 服务已安装并启动：http://本机IP:8765
echo      数据目录：%DATA%
pause
