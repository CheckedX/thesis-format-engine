# 测试指南 - 学术论文格式智能标准化平台

## 系统状态
✅ 所有服务正常运行：
- Express前端: 5000端口 ✅
- Python后端: 8000端口 ✅
- API代理: 正常工作 ✅

## 可用的API接口

### 健康检查
```bash
# 前端健康检查
curl -s http://localhost:5000/health

# 后端健康检查
curl -s http://localhost:5000/api/health
```

### 配置接口
```bash
# 获取格式配置
curl -s http://localhost:5000/api/config
```

### 上传接口
```bash
# 上传测试文件
curl -X POST -F "file=@/tmp/test.docx" http://localhost:5000/api/upload
```

### SSE流式进度
```bash
# 连接SSE流（替换TASK_ID）
curl -N http://localhost:5000/api/stream/TASK_ID
```

### 下载接口
```bash
# 下载格式化文档
curl -O http://localhost:5000/api/download/TASK_ID/docx

# 下载调整报告
curl -O http://localhost:5000/api/download/TASK_ID/report
```

## 测试流程
1. 上传文件 → 获取task_id
2. 连接SSE流 → 实时查看进度
3. 下载结果文件

## 当前状态
- 使用模拟进度流（10秒完成）
- 双文件下载功能正常
- SSE流式输出已配置
