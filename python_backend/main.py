"""
FastAPI 主服务 - 简化测试版
学术论文格式智能标准化平台后端API
"""

import os
import uuid
import json
import asyncio
from datetime import datetime
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# 导入本地模块
from config import get_config
from models import ProcessingStatus, ProcessingStage

# 全局配置和任务存储
CONFIG = get_config()
TASKS = {}  # 任务状态存储
TASK_RESULTS = {}  # 任务结果存储


class ProcessingRequest(BaseModel):
    """处理请求"""
    task_id: Optional[str] = None


class ProcessingResponse(BaseModel):
    """处理响应"""
    task_id: str
    status: str
    progress: float
    message: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    print("🚀 学术论文格式标准化平台启动")
    print(f"📋 配置学校: {CONFIG.get('school', 'Unknown')}")
    print(f"📋 文档类型: {CONFIG.get('document_type', 'Unknown')}")
    yield
    print("🛑 服务关闭，清理资源")
    TASKS.clear()
    TASK_RESULTS.clear()


app = FastAPI(
    title="学术论文格式智能标准化平台",
    description="面向高校学生的论文格式辅助排版工具",
    version="1.0.0",
    lifespan=lifespan
)

# CORS配置 - 允许所有来源（开发环境）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],  # 暴露所有响应头
)


def create_task(filename: str) -> str:
    """创建新任务"""
    task_id = str(uuid.uuid4())[:8]
    TASKS[task_id] = ProcessingStatus(
        task_id=task_id,
        stage=ProcessingStage.UPLOADED,
        progress=0.0,
        message=f"已上传文件: {filename}",
        detail_log=[f"{datetime.now().strftime('%H:%M:%S')} - 文件上传成功: {filename}"],
        created_at=datetime.now().isoformat(),
        updated_at=datetime.now().isoformat()
    )
    return task_id


def update_task(task_id: str, stage: ProcessingStage, progress: float, message: str):
    """更新任务状态"""
    if task_id in TASKS:
        task = TASKS[task_id]
        task.stage = stage
        task.progress = progress
        task.message = message
        task.detail_log.append(f"{datetime.now().strftime('%H:%M:%S')} - {message}")
        task.updated_at = datetime.now().isoformat()


@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "学术论文格式智能标准化平台 API",
        "version": "1.0.0",
        "school": CONFIG.get('school', 'Unknown'),
        "features": ["sse_streaming", "docx_formatting", "pdf_parsing"]
    }


@app.get("/api/health")
@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


@app.post("/api/upload")
@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...)
):
    """
    上传文件并返回task_id
    """
    allowed_extensions = ['.docx', '.pdf']
    file_ext = os.path.splitext(file.filename)[1].lower()

    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式: {file_ext}，仅支持 {', '.join(allowed_extensions)}"
        )

    max_size = 50 * 1024 * 1024
    content = await file.read()
    if len(content) > max_size:
        raise HTTPException(status_code=400, detail="文件过大，最大支持50MB")

    task_id = create_task(file.filename)
    
    # 存储文件内容供后续处理
    TASK_RESULTS[task_id] = {'file_content': content, 'filename': file.filename}

    return ProcessingResponse(
        task_id=task_id,
        status=TASKS[task_id].stage.value,
        progress=TASKS[task_id].progress,
        message=TASKS[task_id].message
    )


@app.get("/api/stream/{task_id}")
@app.get("/stream/{task_id}")
async def stream_processing(task_id: str):
    """
    SSE流式处理接口 - 实时返回处理进度
    """
    if task_id not in TASKS:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    if task_id not in TASK_RESULTS or 'file_content' not in TASK_RESULTS[task_id]:
        raise HTTPException(status_code=400, detail="任务文件不存在")

    async def event_generator():
        """模拟进度流 - 测试前端显示"""
        print(f"开始处理任务: {task_id}")
        
        # 模拟各个阶段
        stages = [
            (10, "正在解析文档结构..."),
            (20, "解析完成，共 156 段"),
            (30, "正在清洗文本（去除隐藏字符、统一全半角）..."),
            (40, "清洗完成，剩余 152 段"),
            (50, "正在分析文档结构（识别标题层级）..."),
            (60, "结构分析完成，标题: {'L1': 3, 'L2': 8, 'L3': 12}"),
            (75, "正在应用格式模板（字体、字号、行距）..."),
            (80, "正在生成Word文档..."),
            (85, "格式渲染完成"),
            (90, "正在生成调整报告..."),
            (100, "处理完成，耗时 8.2 秒"),
        ]
        
        for progress, message in stages:
            update_task(task_id, ProcessingStage.ANALYZING, float(progress), message)
            
            # 标准SSE格式：data: JSON\n\n
            sse_data = json.dumps({
                "type": "progress",
                "task_id": task_id,
                "stage": "analyzing",
                "progress": progress,
                "message": message,
                "log": message,
                "timestamp": datetime.now().isoformat()
            })
            yield f"data: {sse_data}\n\n"
            
            await asyncio.sleep(0.8)
        
        # 保存模拟结果
        TASK_RESULTS[task_id] = {
            'file_content': TASK_RESULTS[task_id]['file_content'],
            'filename': TASK_RESULTS[task_id].get('filename'),
            'docx_bytes': b'',  # 模拟空文件
            'format_report': None,
            'stats': {'total_paragraphs': 156}
        }
        
        # 标记任务完成
        update_task(task_id, ProcessingStage.COMPLETED, 100.0, "处理完成！")
        
        # 发送完成事件（标准SSE格式）
        sse_complete = json.dumps({
            "type": "complete",
            "task_id": task_id,
            "message": "处理完成",
            "stats": {"processing_time": 8.2}
        })
        yield f"data: {sse_complete}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@app.get("/api/status/{task_id}")
@app.get("/status/{task_id}")
async def get_status(task_id: str):
    """获取任务状态"""
    if task_id not in TASKS:
        raise HTTPException(status_code=404, detail="任务不存在")

    task = TASKS[task_id]
    return ProcessingResponse(
        task_id=task_id,
        status=task.stage.value,
        progress=task.progress,
        message=task.message
    )


@app.get("/api/status/{task_id}/detail")
@app.get("/status/{task_id}/detail")
async def get_status_detail(task_id: str):
    """获取任务详细状态"""
    if task_id not in TASKS:
        raise HTTPException(status_code=404, detail="任务不存在")

    task = TASKS[task_id]
    return {
        "task_id": task_id,
        "stage": task.stage.value,
        "progress": task.progress,
        "message": task.message,
        "detail_log": task.detail_log,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "error_message": task.error_message,
    }


@app.get("/api/download/{task_id}/docx")
@app.get("/download/{task_id}/docx")
async def download_docx(task_id: str):
    """下载格式化后的DOCX文件 - 模拟版"""
    if task_id not in TASKS:
        raise HTTPException(status_code=404, detail="任务不存在")

    task = TASKS[task_id]
    if task.stage != ProcessingStage.COMPLETED:
        raise HTTPException(status_code=400, detail="任务尚未完成")

    # 返回模拟文件（实际是空的）
    output_filename = f"formatted_thesis_{task_id}.docx"
    return StreamingResponse(
        b"",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename={output_filename}"}
    )


@app.get("/api/download/{task_id}/report")
@app.get("/download/{task_id}/report")
async def download_report(task_id: str, format: str = "markdown"):
    """下载格式调整报告 - 模拟版"""
    if task_id not in TASKS:
        raise HTTPException(status_code=404, detail="任务不存在")

    task = TASKS[task_id]
    if task.stage != ProcessingStage.COMPLETED:
        raise HTTPException(status_code=400, detail="任务尚未完成")

    content = "# 格式调整报告\n\n这是模拟的报告内容。"
    filename = f"format_report_{task_id}.md"

    return StreamingResponse(
        content.encode('utf-8'),
        media_type="text/markdown",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@app.get("/api/config")
@app.get("/config")
async def get_format_config():
    """获取当前格式配置"""
    return {
        "school": CONFIG.get('school'),
        "document_type": CONFIG.get('document_type'),
        "fonts": CONFIG.get('fonts'),
        "headings": CONFIG.get('headings'),
        "body": CONFIG.get('body'),
        "references": {
            "format": CONFIG.get('references', {}).get('format'),
            "body_size": CONFIG.get('references', {}).get('body_size'),
        },
    }


if __name__ == "__main__":
    import uvicorn
    # 默认Python后端使用8000端口，避免和Express冲突
    port = int(os.getenv("PYTHON_BACKEND_PORT", "8000"))
    print(f"Starting server on port {port}...")
    uvicorn.run(app, host="0.0.0.0", port=port)
