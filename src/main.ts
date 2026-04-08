/**
 * 学术论文格式智能标准化平台 - 前端主逻辑
 * 使用HTTP轮询获取进度（无SSE）
 */

interface ProcessingResponse {
  success: boolean;
  task_id: string;
  status: 'uploaded' | 'processing' | 'completed' | 'failed';
  progress: number;
  message: string;
  error?: string;
}

// 状态管理
let currentTaskId: string | null = null;
let pollingInterval: number | null = null;

// DOM 元素
const elements = {
  uploadZone: document.getElementById('upload-zone') as HTMLElement,
  fileInput: document.getElementById('file-input') as HTMLInputElement,
  uploadSection: document.getElementById('upload-section') as HTMLElement,
  processingSection: document.getElementById('processing-section') as HTMLElement,
  resultSection: document.getElementById('result-section') as HTMLElement,
  fileName: document.getElementById('file-name') as HTMLElement,
  statusMessage: document.getElementById('status-message') as HTMLElement,
  progressBar: document.getElementById('progress-bar') as HTMLElement,
  progressText: document.getElementById('progress-text') as HTMLElement,
  errorSection: document.getElementById('error-section') as HTMLElement,
  errorMessage: document.getElementById('error-message') as HTMLElement,
  downloadDocx: document.getElementById('download-docx') as HTMLAnchorElement,
  downloadReport: document.getElementById('download-report') as HTMLAnchorElement,
  resetBtn: document.getElementById('reset-btn') as HTMLButtonElement,
  stepUpload: document.getElementById('step-upload') as HTMLElement,
  stepProcess: document.getElementById('step-process') as HTMLElement,
  stepResult: document.getElementById('step-result') as HTMLElement,
  logContainer: document.getElementById('log-container') as HTMLElement,
};

/**
 * 初始化应用
 */
function init(): void {
  setupEventListeners();
  updateStepIndicator('upload');
}

/**
 * 设置事件监听器
 */
function setupEventListeners(): void {
  elements.uploadZone.addEventListener('click', () => {
    elements.fileInput.click();
  });

  elements.fileInput.addEventListener('change', handleFileSelect);
  elements.uploadZone.addEventListener('dragover', handleDragOver);
  elements.uploadZone.addEventListener('dragleave', handleDragLeave);
  elements.uploadZone.addEventListener('drop', handleDrop);
  elements.resetBtn.addEventListener('click', resetApplication);
}

/**
 * 处理文件选择
 */
function handleFileSelect(event: Event): void {
  const input = event.target as HTMLInputElement;
  const files = input.files;
  if (files && files.length > 0) {
    uploadFile(files[0]);
  }
}

/**
 * 处理拖拽
 */
function handleDragOver(event: DragEvent): void {
  event.preventDefault();
  event.stopPropagation();
  elements.uploadZone.classList.add('dragover');
}

function handleDragLeave(event: DragEvent): void {
  event.preventDefault();
  event.stopPropagation();
  elements.uploadZone.classList.remove('dragover');
}

function handleDrop(event: DragEvent): void {
  event.preventDefault();
  event.stopPropagation();
  elements.uploadZone.classList.remove('dragover');

  const files = event.dataTransfer?.files;
  if (files && files.length > 0) {
    const file = files[0];
    if (validateFile(file)) {
      uploadFile(file);
    }
  }
}

/**
 * 验证文件
 */
function validateFile(file: File): boolean {
  const allowedTypes = ['.docx', '.pdf'];
  const fileExt = file.name.substring(file.name.lastIndexOf('.')).toLowerCase();

  if (!allowedTypes.includes(fileExt)) {
    showError(`不支持的文件格式：${fileExt}。仅支持 DOCX 和 PDF 格式。`);
    return false;
  }

  const maxSize = 50 * 1024 * 1024;
  if (file.size > maxSize) {
    showError('文件过大，最大支持 50MB。');
    return false;
  }

  return true;
}

/**
 * 上传文件
 */
async function uploadFile(file: File): Promise<void> {
  const formData = new FormData();
  formData.append('file', file);

  showProcessing(file.name);
  addLog(`开始上传文件: ${file.name}`);

  try {
    const response = await fetch('/api/upload', {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.error || `上传失败: HTTP ${response.status}`);
    }

    const data: ProcessingResponse = await response.json();

    if (!data.success) {
      throw new Error(data.error || '上传失败');
    }

    currentTaskId = data.task_id;
    addLog(`文件上传成功，任务ID: ${data.task_id}`);
    addLog('开始处理，请稍候…');

    // 启动HTTP轮询
    startPolling(data.task_id);

  } catch (error) {
    showError(error instanceof Error ? error.message : '上传失败，请重试。');
  }
}

/**
 * HTTP轮询获取进度
 */
async function startPolling(taskId: string): Promise<void> {
  const maxAttempts = 120; // 最多轮询120次（约6分钟）
  let attempts = 0;

  const poll = async () => {
    if (attempts >= maxAttempts) {
      addLog('处理超时，请刷新页面重试');
      return;
    }

    try {
      const response = await fetch(`/api/status/${taskId}`);

      if (!response.ok) {
        throw new Error(`查询失败: HTTP ${response.status}`);
      }

      const data: ProcessingResponse = await response.json();

      if (!data.success) {
        throw new Error(data.error || '查询失败');
      }

      // 更新进度显示
      updateProgress(data.progress, data.message);
      addLog(`${data.progress}% - ${data.message}`);

      if (data.status === 'completed') {
        addLog('处理完成！');
        showResult();
        return;
      }

      if (data.status === 'failed') {
        addLog(`处理失败: ${data.message}`);
        showError(data.message || '处理失败');
        return;
      }

      // 继续轮询
      attempts++;
      pollingInterval = window.setTimeout(poll, 3000);

    } catch (error) {
      addLog(`查询出错: ${error instanceof Error ? error.message : '未知错误'}`);
      attempts++;
      pollingInterval = window.setTimeout(poll, 3000);
    }
  };

  // 开始轮询
  poll();
}

/**
 * 更新进度显示
 */
function updateProgress(progress: number, message: string): void {
  elements.progressBar.style.width = `${progress}%`;
  elements.progressText.textContent = `${progress}%`;
  elements.statusMessage.textContent = message;
}

/**
 * 显示处理中界面
 */
function showProcessing(fileName: string): void {
  elements.fileName.textContent = fileName;
  elements.uploadSection.style.display = 'none';
  elements.processingSection.style.display = 'block';
  elements.resultSection.style.display = 'none';
  elements.errorSection.style.display = 'none';

  // 重置进度
  updateProgress(0, '准备处理…');
  elements.logContainer.innerHTML = '';

  updateStepIndicator('process');
}

/**
 * 显示结果界面
 */
function showResult(): void {
  elements.uploadSection.style.display = 'none';
  elements.processingSection.style.display = 'none';
  elements.resultSection.style.display = 'block';
  elements.errorSection.style.display = 'none';
  updateStepIndicator('result');

  // 设置下载链接
  if (currentTaskId) {
    elements.downloadDocx.href = `/api/download/${currentTaskId}`;
    elements.downloadDocx.download = `formatted_${currentTaskId}.docx`;
  }
}

/**
 * 显示错误
 */
function showError(message: string): void {
  elements.errorMessage.textContent = message;
  elements.errorSection.style.display = 'block';

  if (elements.processingSection.style.display === 'block') {
    elements.processingSection.style.display = 'none';
  }
}

/**
 * 重置应用
 */
function resetApplication(): void {
  // 停止轮询
  if (pollingInterval) {
    clearTimeout(pollingInterval);
    pollingInterval = null;
  }

  currentTaskId = null;
  elements.fileInput.value = '';
  elements.logContainer.innerHTML = '';
  elements.errorSection.style.display = 'none';

  elements.uploadSection.style.display = 'block';
  elements.processingSection.style.display = 'none';
  elements.resultSection.style.display = 'none';
  updateStepIndicator('upload');
}

/**
 * 更新步骤指示器
 */
function updateStepIndicator(step: 'upload' | 'process' | 'result'): void {
  const steps = {
    upload: elements.stepUpload,
    process: elements.stepProcess,
    result: elements.stepResult,
  };

  Object.values(steps).forEach(el => {
    el.classList.remove('step-active', 'step-completed');
    el.classList.add('step-pending');
  });

  if (step === 'upload') {
    steps.upload.classList.remove('step-pending');
    steps.upload.classList.add('step-active');
  } else if (step === 'process') {
    steps.upload.classList.remove('step-pending');
    steps.upload.classList.add('step-completed');
    steps.process.classList.remove('step-pending');
    steps.process.classList.add('step-active');
  } else if (step === 'result') {
    steps.upload.classList.remove('step-pending');
    steps.upload.classList.add('step-completed');
    steps.process.classList.remove('step-pending');
    steps.process.classList.add('step-completed');
    steps.result.classList.remove('step-pending');
    steps.result.classList.add('step-completed');
  }
}

/**
 * 添加日志
 */
function addLog(message: string): void {
  const logEntry = document.createElement('div');
  logEntry.className = 'log-entry';
  const timestamp = new Date().toLocaleTimeString();
  logEntry.textContent = `[${timestamp}] ${message}`;
  elements.logContainer.appendChild(logEntry);
  elements.logContainer.scrollTop = elements.logContainer.scrollHeight;
}

// 初始化
init();
