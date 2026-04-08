# 学术论文格式智能标准化平台

## 项目概述

面向高校学生的轻量级Web应用，用于自动标准化学术论文格式。用户上传格式混乱的DOCX/PDF论文后，系统自动清洗、识别结构、映射排版规则，最终输出严格符合学校毕业论文规范的DOCX文件。

**技术栈**: Vite + TypeScript + Express + Python FastAPI

## 目录结构

```
├── python_backend/          # Python后端服务
│   ├── main.py             # FastAPI主服务
│   ├── config.py           # 格式配置（学校规范）
│   ├── parser.py           # 文档解析模块
│   ├── preprocessor.py     # 预处理模块
│   ├── llm_client.py       # LLM调用模块
│   ├── renderer.py         # 格式渲染引擎
│   ├── report_generator.py # 报告生成器
│   ├── models.py           # 数据模型
│   └── requirements.txt    # Python依赖
├── server/                  # Express服务端
│   ├── server.ts           # 服务入口
│   ├── routes/             # API路由
│   └── vite.ts             # Vite集成
├── src/                     # 前端源码
│   ├── index.html          # 入口页面
│   ├── index.ts            # 入口脚本
│   ├── main.ts             # 主逻辑
│   └── index.css           # 样式
├── scripts/                 # 构建脚本
└── package.json            # Node依赖
```

## 开发命令

```bash
# 安装依赖
pnpm install
cd python_backend && pip install -r requirements.txt

# 开发模式（同时启动前后端）
pnpm dev

# 仅启动前端
pnpm dev:frontend

# 仅启动Python后端
cd python_backend && python main.py

# 构建
pnpm build

# 生产环境启动
pnpm start
```

## 核心处理流程

1. **上传文档** → 前端拖拽上传DOCX/PDF
2. **预处理** → 清洗隐藏字符、统一全半角、合并异常换行
3. **结构分析** → LLM识别标题层级、段落类型
4. **格式渲染** → python-docx应用学校规范模板
5. **生成报告** → Markdown/HTML差异报告

## 格式规范配置

编辑 `python_backend/config.py` 中的 `THESIS_FORMAT_CONFIG`：

```python
{
  "school": "北京第二外国语学院",
  "fonts": {"chinese": "宋体", "english": "Times New Roman"},
  "headings": {
    "L1": {"size": 16, "bold": True, "align": "center"},  # 一级标题
    "L2": {"size": 14, "bold": True, "align": "left"},   # 二级标题
    # ...
  },
  "body": {"line_spacing": 1.5, "indent_first": 2},
  "references": {"format": "GB/T 7714-2015"},
}
```

## API接口

| 接口 | 方法 | 说明 |
|------|------|------|
| /api/upload | POST | 上传文件，返回task_id |
| /api/status/{id} | GET | 获取任务状态 |
| /api/download/{id}/docx | GET | 下载格式化文档 |
| /api/download/{id}/report | GET | 下载调整报告 |

## 环境变量

```bash
# LLM配置（可选）
LLM_API_KEY=your_api_key
LLM_PLATFORM=kimi  # 或 qwen, deepseek

# 服务端口
DEPLOY_RUN_PORT=5000  # Express前端
PYTHON_BACKEND_PORT=8000  # Python后端
```

## 注意事项

1. **隐私安全**: 文件仅保存在内存中处理，完成后立即销毁
2. **LLM依赖**: 无API Key时使用规则分析，效果略有下降
3. **人工复核**: 必须下载后在Word中按F9更新目录页码
4. **参考文献**: 缺失字段标记为[待补充]，需人工补全
