# 学术论文格式智能标准化平台

面向高校学生的轻量级Web应用，用于自动标准化学术论文格式。用户上传格式混乱的DOCX/PDF论文后，系统自动清洗、识别结构、映射排版规则，最终输出严格符合学校毕业论文规范的DOCX文件。

## 核心功能

- **智能文档解析**: 支持 DOCX 和 PDF 格式，自动提取文本和结构
- **预处理清洗**: 清理隐藏字符、统一全半角、合并异常换行、标准化中文标点
- **LLM结构识别**: 调用大语言模型智能识别标题层级和段落类型
- **格式标准化**: 自动应用学校规范模板（字体、字号、行距、缩进等）
- **参考文献处理**: GB/T 7714-2015 格式，标记缺失字段
- **目录自动生成**: 插入Word自动目录域代码
- **差异报告**: 生成Markdown/HTML格式调整报告，标注需人工复核项

## 技术架构

### 前端
- **Vite** + **TypeScript** + **Tailwind CSS**
- Anthropic Claude 极简人文主义设计风格
- 拖拽上传、实时进度展示、双文件下载

### 后端
- **Express**: 前端API网关和静态文件服务
- **Python FastAPI**: 文档处理核心服务
  - `python-docx`: DOCX文件读写
  - `pdfplumber`: PDF文本提取
  - 自研LLM客户端: 支持 Kimi/Qwen/DeepSeek

## 快速开始

### 环境要求
- Node.js 18+
- Python 3.9+
- pnpm 9+

### 安装依赖

```bash
# Node依赖
pnpm install

# Python依赖
cd python_backend
pip install -r requirements.txt
```

### 配置LLM（可选）

如需使用LLM增强结构识别精度，配置环境变量：

```bash
export LLM_API_KEY="your_api_key"
export LLM_PLATFORM="kimi"  # 支持 kimi, qwen, deepseek
```

无配置时将使用规则分析，效果略有下降。

### 启动服务

```bash
# 开发模式（自动启动前后端）
pnpm dev

# 仅启动前端
pnpm dev:frontend

# 仅启动Python后端
cd python_backend && python main.py
```

访问 http://localhost:5000

### 生产部署

```bash
# 构建
pnpm build

# 启动
pnpm start
```

## 单校格式配置

编辑 `python_backend/config.py` 修改格式规范：

```python
THESIS_FORMAT_CONFIG = {
    "school": "北京第二外国语学院",
    "page": {"margin": [2.54, 2.54, 2.54, 2.54]},
    "fonts": {"chinese": "宋体", "english": "Times New Roman"},
    "headings": {
        "L1": {"size": 16, "bold": True, "align": "center"},
        "L2": {"size": 14, "bold": True, "align": "left"},
        "L3": {"size": 12, "bold": True, "align": "left"},
    },
    "body": {"line_spacing": 1.5, "indent_first": 2},
    "references": {"format": "GB/T 7714-2015"},
}
```

## API接口

| 接口 | 方法 | 说明 |
|------|------|------|
| POST /api/upload | multipart/form-data | 上传文件，返回task_id |
| GET /api/status/{task_id} | - | 获取任务状态 |
| GET /api/status/{task_id}/detail | - | 获取详细状态（含日志） |
| GET /api/download/{task_id}/docx | - | 下载格式化文档 |
| GET /api/download/{task_id}/report | format=markdown\|html | 下载调整报告 |
| GET /api/config | - | 获取格式配置 |

## 使用流程

1. **上传论文**: 拖拽或点击上传DOCX/PDF文件（≤50MB）
2. **等待处理**: 查看实时进度和日志
3. **下载结果**: 获取格式化后的DOCX和差异报告
4. **人工复核**: 
   - 在Word中按 `F9` 更新目录页码
   - 核对标题层级和参考文献
   - 补充标记为 `[待补充]` 的字段

## 安全与隐私

- **不存储**: 上传文件仅保存在内存中处理
- **不训练**: 不用于模型训练或数据收集
- **不联网**: 不对外联网检索补充信息
- **即销毁**: 处理完成后立即销毁临时文件

## 已知限制

1. **必须人工复核**: 不承诺100%免检，所有输出需人工核对
2. **目录页码**: 需下载后在Word中手动更新
3. **参考文献**: 不补全缺失字段，仅标记为 `[待补充]`
4. **复杂公式**: 保留原图占位，建议手动核对

## 项目结构

```
├── python_backend/          # Python后端服务
│   ├── main.py             # FastAPI主服务
│   ├── config.py           # 格式配置
│   ├── parser.py           # 文档解析
│   ├── preprocessor.py     # 预处理
│   ├── llm_client.py       # LLM调用
│   ├── renderer.py         # 格式渲染
│   └── report_generator.py # 报告生成
├── server/                  # Express服务端
├── src/                     # 前端源码
├── scripts/                 # 构建脚本
└── AGENTS.md               # 开发文档
```

## 许可证

MIT License

## 致谢

- 设计灵感: Anthropic Claude 极简人文主义设计风格
- 技术栈: Vite, Express, FastAPI, python-docx
