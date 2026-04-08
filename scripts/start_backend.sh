#!/bin/bash
# 启动 Python 后端服务

cd "$(dirname "$0")/../python_backend"

echo "🐍 启动 Python 后端服务..."

# 检查虚拟环境
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# 安装依赖（如果需要）
pip install -q -r requirements.txt

# 启动服务
export PYTHON_BACKEND_PORT=${PYTHON_BACKEND_PORT:-8000}
python main.py
