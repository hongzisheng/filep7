@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================
echo   FLIP SEVEN - 七连翻 启动脚本
echo ============================================

where python >nul 2>nul
if errorlevel 1 (
  echo [错误] 没有找到 Python，请先安装 Python 3.10 或更高版本。
  pause
  exit /b 1
)

if "%HOST%"=="" set "HOST=0.0.0.0"

echo [1/3] 安装后端依赖...
python -m pip install -q -r requirements.txt
if errorlevel 1 (
  echo [错误] 后端依赖安装失败。
  pause
  exit /b 1
)

if not exist "frontend\dist\index.html" (
  where npm >nul 2>nul
  if errorlevel 1 (
    echo [错误] 尚未构建前端，且没有找到 npm，请先安装 Node.js 20+。
    pause
    exit /b 1
  )
  echo [2/3] 安装前端依赖并构建...
  pushd frontend
  if not exist "node_modules" call npm install --no-audit --no-fund
  call npm run build
  popd
) else (
  echo [2/3] 检测到已构建的前端产物 frontend\dist，跳过构建。
)

echo [3/3] 启动服务：http://127.0.0.1:5000  （监听 %HOST%:5000，支持局域网与花生壳穿透）
echo       （按 Ctrl+C 停止；可用环境变量 PORT / HOST 修改端口与监听地址）
cd backend
python app.py
if errorlevel 1 (
  echo [错误] 服务启动失败，请检查上方报错信息。
  pause
)
