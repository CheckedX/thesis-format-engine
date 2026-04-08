import { Router, Request, Response, NextFunction } from 'express';
import multer from 'multer';
import path from 'path';
import { v4 as uuidv4 } from 'uuid';
import mammoth from 'mammoth';
import {
  Document, Packer, Paragraph, TextRun,
  HeadingLevel, AlignmentType,
  PageNumber, NumberFormat,
  Footer, Header,
  SectionType, PageBreak,
  Tab, TabStopType, TabStopPosition,
} from 'docx';

const router = Router();

// 内存存储（不保存到磁盘，符合隐私要求）
const upload = multer({ storage: multer.memoryStorage() });

// ========== 字号常量（半磅值）==========
const FONT_SIZE = {
  YI_HAO: 52,        // 一号 = 26pt
  XIAO_ER_HAO: 36,   // 小二号 = 18pt
  SAN_HAO: 32,        // 三号 = 16pt
  XIAO_SAN_HAO: 30,  // 小三号 = 15pt
  SI_HAO: 28,         // 四号 = 14pt
  XIAO_SI_HAO: 24,   // 小四号 = 12pt
  WU_HAO: 21,         // 五号 = 10.5pt
};

// 页面边距（twips，1cm = 567 twips）
const PAGE_MARGINS = {
  top: 1418,     // 2.5cm
  bottom: 1418,  // 2.5cm
  left: 1701,    // 2cm + 1cm装订线 = 3cm
  right: 1134,   // 2cm
};

// 行距
const LINE_SPACING = 360; // 1.5倍行距

// 首行缩进（2个字符宽度，小四号约480 twips）
const FIRST_LINE_INDENT = 480;

// 任务存储
interface Task {
  taskId: string;
  status: 'uploaded' | 'processing' | 'completed' | 'failed';
  progress: number;
  message: string;
  fileName: string;
  fileBuffer?: Buffer;       // 原始上传文件
  resultBuffer?: Buffer;     // 处理后的文件
  createdAt: Date;
}

const tasks = new Map<string, Task>();

// 清理旧任务（1小时后）
setInterval(() => {
  const now = new Date();
  for (const [taskId, task] of tasks) {
    if (now.getTime() - task.createdAt.getTime() > 60 * 60 * 1000) {
      tasks.delete(taskId);
    }
  }
}, 10 * 60 * 1000);

/**
 * 处理文件 - 按照北二外论文格式规范生成docx
 */
async function processFile(taskId: string) {
  const task = tasks.get(taskId);
  if (!task || !task.fileBuffer) {
    console.error(`[${taskId}] 任务不存在或没有文件数据`);
    return;
  }

  task.status = 'processing';

  try {
    // ========== 阶段1：解析原文档 ==========
    task.progress = 10;
    task.message = '正在解析文档结构...';
    console.log(`[${taskId}] 开始解析文档...`);

    const result = await mammoth.extractRawText({ buffer: task.fileBuffer });
    const rawText = result.value;
    const lines = rawText.split('\n').filter(line => line.trim() !== '');

    if (lines.length === 0) {
      throw new Error('文档内容为空');
    }

    console.log(`[${taskId}] 解析完成，共 ${lines.length} 行`);

    // ========== 阶段2：智能识别文档结构 ==========
    task.progress = 20;
    task.message = '正在智能识别文档结构...';

    // 尝试识别各部分
    const titleLine = lines[0]; // 第一行作为论文标题

    // 识别关键段落
    let abstractIndex = -1;
    let keywordsIndex = -1;
    let bodyStartIndex = 1; // 默认从第2行开始是正文
    let referencesIndex = -1;
    let acknowledgmentIndex = -1;

    for (let i = 0; i < lines.length; i++) {
      const trimmed = lines[i].trim();
      if (/^摘\s*要/.test(trimmed) && abstractIndex === -1) {
        abstractIndex = i;
      } else if (/^关\s*键\s*词/.test(trimmed) && keywordsIndex === -1) {
        keywordsIndex = i;
      } else if (/^(参考文献|参\s*考\s*文\s*献|References)$/i.test(trimmed)) {
        referencesIndex = i;
      } else if (/^(致\s*谢|鸣\s*谢|Acknowledgment)/i.test(trimmed)) {
        acknowledgmentIndex = i;
      }
    }

    // 确定正文起始位置
    if (keywordsIndex !== -1) {
      bodyStartIndex = keywordsIndex + 1;
    } else if (abstractIndex !== -1) {
      bodyStartIndex = abstractIndex + 1;
    }

    console.log(`[${taskId}] 结构识别: 标题=${titleLine.substring(0, 20)}..., 摘要=${abstractIndex}, 关键词=${keywordsIndex}, 正文=${bodyStartIndex}, 参考文献=${referencesIndex}, 致谢=${acknowledgmentIndex}`);

    // ========== 阶段3：构建格式化文档 ==========
    task.progress = 40;
    task.message = '正在应用学术论文格式模板...';

    const children: Paragraph[] = [];

    // ---------- 封面标题页 ----------
    // 空3行
    for (let i = 0; i < 3; i++) {
      children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));
    }

    // 论文标题（一号加粗宋体，居中）
    children.push(new Paragraph({
      children: [
        new TextRun({
          text: titleLine.trim(),
          bold: true,
          size: FONT_SIZE.YI_HAO,
          font: { name: '宋体', eastAsia: '宋体' },
        }),
      ],
      alignment: AlignmentType.CENTER,
      spacing: { after: 200, line: LINE_SPACING },
    }));

    // 空6行
    for (let i = 0; i < 6; i++) {
      children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));
    }

    // 封面信息项（小二号加粗宋体）
    const coverItems = [
      '指导教师：________________',
      '作    者：________________',
      '院  （系）：________________',
      '专    业：________________',
      '学    号：________________',
      '完成时间：________________',
    ];

    for (const item of coverItems) {
      children.push(new Paragraph({
        children: [
          new TextRun({
            text: item,
            bold: true,
            size: FONT_SIZE.XIAO_ER_HAO,
            font: { name: '宋体', eastAsia: '宋体' },
          }),
        ],
        alignment: AlignmentType.LEFT,
        indent: { left: 2268 }, // 约4cm左缩进
        spacing: { after: 100, line: LINE_SPACING },
      }));
    }

    // 分页
    children.push(new Paragraph({
      children: [new PageBreak()],
    }));

    // ---------- 原创性声明页 ----------
    // 空2行
    children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));
    children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));

    // "原创性声明"标题（小二号加粗宋体，居中）
    children.push(new Paragraph({
      children: [
        new TextRun({
          text: '原创性声明',
          bold: true,
          size: FONT_SIZE.XIAO_ER_HAO,
          font: { name: '宋体', eastAsia: '宋体' },
        }),
      ],
      alignment: AlignmentType.CENTER,
      spacing: { before: 200, after: 200, line: LINE_SPACING },
    }));

    // 声明正文（四号宋体，首行缩进两格）
    const declarationText = '本人郑重声明：所呈交的学位论文，是本人在导师指导下进行研究工作所取得的成果。除文中已经注明引用的内容外，本论文不含其他个人或集体已经发表或撰写过的作品成果。对本文的研究作出重要贡献的个人和集体，均已在文中以明确方式标明。本声明的法律结果由本人承担。';

    children.push(new Paragraph({
      children: [
        new TextRun({
          text: declarationText,
          size: FONT_SIZE.SI_HAO,
          font: { name: '宋体', eastAsia: '宋体' },
        }),
      ],
      indent: { firstLine: FIRST_LINE_INDENT },
      spacing: { after: 200, line: LINE_SPACING },
    }));

    // 空2行
    children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));
    children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));

    // 声明人签名和日期（四号加粗宋体）
    children.push(new Paragraph({
      children: [
        new TextRun({
          text: '声明人签名：',
          bold: true,
          size: FONT_SIZE.SI_HAO,
          font: { name: '宋体', eastAsia: '宋体' },
        }),
      ],
      alignment: AlignmentType.RIGHT,
      spacing: { after: 100, line: LINE_SPACING },
      indent: { right: 1134 },
    }));

    children.push(new Paragraph({
      children: [
        new TextRun({
          text: '日期：',
          bold: true,
          size: FONT_SIZE.SI_HAO,
          font: { name: '宋体', eastAsia: '宋体' },
        }),
      ],
      alignment: AlignmentType.RIGHT,
      spacing: { after: 200, line: LINE_SPACING },
      indent: { right: 1134 },
    }));

    // 分页
    children.push(new Paragraph({
      children: [new PageBreak()],
    }));

    // ---------- 中文摘要页 ----------
    // 空2行
    children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));
    children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));

    // "摘要"标题（小二号加粗宋体，居中）
    children.push(new Paragraph({
      children: [
        new TextRun({
          text: '摘  要',
          bold: true,
          size: FONT_SIZE.XIAO_ER_HAO,
          font: { name: '宋体', eastAsia: '宋体' },
        }),
      ],
      alignment: AlignmentType.CENTER,
      spacing: { before: 200, after: 200, line: LINE_SPACING },
    }));

    // 摘要内容（小四号宋体，首行缩进两格）
    if (abstractIndex !== -1) {
      // 使用原文档中的摘要内容
      const abstractEnd = keywordsIndex !== -1 ? keywordsIndex : bodyStartIndex;
      for (let i = abstractIndex + 1; i < abstractEnd; i++) {
        const text = lines[i].trim();
        if (text && !/^摘\s*要/.test(text)) {
          children.push(new Paragraph({
            children: [
              new TextRun({
                text: text,
                size: FONT_SIZE.XIAO_SI_HAO,
                font: { name: '宋体', eastAsia: '宋体' },
              }),
            ],
            indent: { firstLine: FIRST_LINE_INDENT },
            spacing: { after: 0, line: LINE_SPACING },
          }));
        }
      }
    } else {
      // 没有找到摘要，添加占位
      children.push(new Paragraph({
        children: [
          new TextRun({
            text: '（请在此处填写摘要，200-300字）',
            size: FONT_SIZE.XIAO_SI_HAO,
            font: { name: '宋体', eastAsia: '宋体' },
            color: '999999', // 灰色占位提示
          }),
        ],
        indent: { firstLine: FIRST_LINE_INDENT },
        spacing: { after: 0, line: LINE_SPACING },
      }));
    }

    // 关键词（小四号加粗宋体标签 + 小四号宋体内容，分号分隔）
    if (keywordsIndex !== -1) {
      const kwLine = lines[keywordsIndex].replace(/^关\s*键\s*词\s*[:：]?\s*/, '').trim();
      children.push(new Paragraph({
        children: [
          new TextRun({
            text: '关键词：',
            bold: true,
            size: FONT_SIZE.XIAO_SI_HAO,
            font: { name: '宋体', eastAsia: '宋体' },
          }),
          new TextRun({
            text: kwLine,
            size: FONT_SIZE.XIAO_SI_HAO,
            font: { name: '宋体', eastAsia: '宋体' },
          }),
        ],
        indent: { firstLine: FIRST_LINE_INDENT },
        spacing: { before: 200, after: 0, line: LINE_SPACING },
      }));
    } else {
      children.push(new Paragraph({
        children: [
          new TextRun({
            text: '关键词：',
            bold: true,
            size: FONT_SIZE.XIAO_SI_HAO,
            font: { name: '宋体', eastAsia: '宋体' },
          }),
          new TextRun({
            text: '（请填写3-5个关键词，用分号分隔）',
            size: FONT_SIZE.XIAO_SI_HAO,
            font: { name: '宋体', eastAsia: '宋体' },
            color: '999999',
          }),
        ],
        indent: { firstLine: FIRST_LINE_INDENT },
        spacing: { before: 200, after: 0, line: LINE_SPACING },
      }));
    }

    // 分页
    children.push(new Paragraph({
      children: [new PageBreak()],
    }));

    // ---------- 目录页（占位） ----------
    // 空1行
    children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));

    // "目录"标题（小二号加粗宋体，居中）
    children.push(new Paragraph({
      children: [
        new TextRun({
          text: '目  录',
          bold: true,
          size: FONT_SIZE.XIAO_ER_HAO,
          font: { name: '宋体', eastAsia: '宋体' },
        }),
      ],
      alignment: AlignmentType.CENTER,
      spacing: { before: 200, after: 400, line: LINE_SPACING },
    }));

    children.push(new Paragraph({
      children: [
        new TextRun({
          text: '（目录将根据正文标题自动生成，请在 Word 中更新目录域）',
          size: FONT_SIZE.XIAO_SI_HAO,
          font: { name: '宋体', eastAsia: '宋体' },
          color: '999999',
        }),
      ],
      spacing: { after: 0, line: LINE_SPACING },
    }));

    // 分页
    children.push(new Paragraph({
      children: [new PageBreak()],
    }));

    // ========== 阶段4：处理正文部分 ==========
    task.progress = 60;
    task.message = '正在格式化正文内容...';

    // 确定正文范围
    const bodyEndIndex = referencesIndex !== -1
      ? referencesIndex
      : (acknowledgmentIndex !== -1 ? acknowledgmentIndex : lines.length);

    for (let i = bodyStartIndex; i < bodyEndIndex; i++) {
      const text = lines[i].trim();
      if (!text) continue;

      // 跳过已处理的标题行
      if (i === 0) continue;

      // 判断标题层级
      const level1Match = text.match(/^(\d+)\s+(.+)$/) || text.match(/^(第[一二三四五六七八九十]+[章节])\s*(.+)$/);
      const level2Match = text.match(/^(\d+\.\d+)\s+(.+)$/);
      const level3Match = text.match(/^(\d+\.\d+\.\d+)\s+(.+)$/);
      const level4Match = text.match(/^(\d+\.\d+\.\d+\.\d+)\s+(.+)$/);

      if (level4Match) {
        // 四级标题：小四号宋体，缩进两格
        children.push(new Paragraph({
          children: [
            new TextRun({
              text: text,
              size: FONT_SIZE.XIAO_SI_HAO,
              font: { name: '宋体', eastAsia: '宋体' },
            }),
          ],
          indent: { firstLine: FIRST_LINE_INDENT },
          spacing: { before: 100, after: 100, line: LINE_SPACING },
        }));
      } else if (level3Match) {
        // 三级标题：小四号加粗宋体，缩进两格
        children.push(new Paragraph({
          children: [
            new TextRun({
              text: text,
              bold: true,
              size: FONT_SIZE.XIAO_SI_HAO,
              font: { name: '宋体', eastAsia: '宋体' },
            }),
          ],
          indent: { firstLine: FIRST_LINE_INDENT },
          spacing: { before: 100, after: 100, line: LINE_SPACING },
        }));
      } else if (level2Match) {
        // 二级标题：四号加粗宋体，顶格，末尾不加标点
        children.push(new Paragraph({
          children: [
            new TextRun({
              text: text,
              bold: true,
              size: FONT_SIZE.SI_HAO,
              font: { name: '宋体', eastAsia: '宋体' },
            }),
          ],
          spacing: { before: 200, after: 100, line: LINE_SPACING },
        }));
      } else if (level1Match) {
        // 一级标题：小三号加粗宋体，居中
        children.push(new Paragraph({
          children: [
            new TextRun({
              text: text,
              bold: true,
              size: FONT_SIZE.XIAO_SAN_HAO,
              font: { name: '宋体', eastAsia: '宋体' },
            }),
          ],
          alignment: AlignmentType.CENTER,
          spacing: { before: 200, after: 200, line: LINE_SPACING },
        }));
      } else {
        // 正文段落：小四号宋体，首行缩进两格
        children.push(new Paragraph({
          children: [
            new TextRun({
              text: text,
              size: FONT_SIZE.XIAO_SI_HAO,
              font: { name: '宋体', eastAsia: '宋体' },
            }),
          ],
          indent: { firstLine: FIRST_LINE_INDENT },
          spacing: { after: 0, line: LINE_SPACING },
        }));
      }
    }

    // ========== 阶段5：参考文献 ==========
    task.progress = 80;
    task.message = '正在格式化参考文献...';

    if (referencesIndex !== -1) {
      // 分页
      children.push(new Paragraph({
        children: [new PageBreak()],
      }));

      // "参考文献"标题（小二号加粗宋体，居中）
      children.push(new Paragraph({
        children: [
          new TextRun({
            text: '参考文献',
            bold: true,
            size: FONT_SIZE.XIAO_ER_HAO,
            font: { name: '宋体', eastAsia: '宋体' },
          }),
        ],
        alignment: AlignmentType.CENTER,
        spacing: { before: 200, after: 200, line: LINE_SPACING },
      }));

      // 参考文献内容（五号宋体）
      const refEnd = acknowledgmentIndex !== -1 ? acknowledgmentIndex : lines.length;
      for (let i = referencesIndex + 1; i < refEnd; i++) {
        const text = lines[i].trim();
        if (!text) continue;
        children.push(new Paragraph({
          children: [
            new TextRun({
              text: text,
              size: FONT_SIZE.WU_HAO,
              font: { name: '宋体', eastAsia: '宋体' },
            }),
          ],
          spacing: { after: 60, line: LINE_SPACING },
        }));
      }
    }

    // ========== 阶段6：致谢/鸣谢 ==========
    if (acknowledgmentIndex !== -1) {
      children.push(new Paragraph({
        children: [new PageBreak()],
      }));

      // 空2行
      children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));
      children.push(new Paragraph({ spacing: { after: 0, line: LINE_SPACING } }));

      // "致谢"标题（小二号加粗宋体，居中）
      children.push(new Paragraph({
        children: [
          new TextRun({
            text: lines[acknowledgmentIndex].trim(),
            bold: true,
            size: FONT_SIZE.XIAO_ER_HAO,
            font: { name: '宋体', eastAsia: '宋体' },
          }),
        ],
        alignment: AlignmentType.CENTER,
        spacing: { before: 200, after: 200, line: LINE_SPACING },
      }));

      // 致谢内容（小四号宋体，首行缩进）
      for (let i = acknowledgmentIndex + 1; i < lines.length; i++) {
        const text = lines[i].trim();
        if (!text) continue;
        children.push(new Paragraph({
          children: [
            new TextRun({
              text: text,
              size: FONT_SIZE.XIAO_SI_HAO,
              font: { name: '宋体', eastAsia: '宋体' },
            }),
          ],
          indent: { firstLine: FIRST_LINE_INDENT },
          spacing: { after: 0, line: LINE_SPACING },
        }));
      }
    }

    // ========== 阶段7：生成文档 ==========
    task.progress = 90;
    task.message = '正在生成格式化文档...';

    // 页脚（页码：五号宋体，底端右侧）
    const pageFooter = new Footer({
      children: [
        new Paragraph({
          children: [
            new TextRun({
              children: [PageNumber.CURRENT],
              size: FONT_SIZE.WU_HAO,
              font: { name: '宋体', eastAsia: '宋体' },
            }),
          ],
          alignment: AlignmentType.RIGHT,
        }),
      ],
    });

    const doc = new Document({
      sections: [
        {
          properties: {
            page: {
              margin: PAGE_MARGINS,
              size: {
                width: 11906,  // A4 宽度 (210mm)
                height: 16838, // A4 高度 (297mm)
              },
            },
          },
          footers: {
            default: pageFooter,
          },
          children: children,
        },
      ],
    });

    // 生成 Buffer
    const buffer = await Packer.toBuffer(doc);

    task.resultBuffer = buffer;
    task.progress = 100;
    task.message = '处理完成';
    task.status = 'completed';

    console.log(`[${taskId}] 处理完成，文件大小: ${buffer.length} 字节`);

  } catch (error: any) {
    console.error(`[${taskId}] 处理文件失败:`, error);
    task.status = 'failed';
    task.message = `处理失败: ${error.message}`;
  }
}

/**
 * 文件上传接口
 */
router.post('/api/upload', upload.single('file'), (req: Request, res: Response) => {
  try {
    if (!req.file) {
      return res.status(400).json({ success: false, error: '没有上传文件' });
    }

    const fileName = req.file.originalname;
    const fileExt = path.extname(fileName).toLowerCase();

    // 验证文件类型
    if (!['.docx', '.pdf'].includes(fileExt)) {
      return res.status(400).json({ success: false, error: '仅支持 DOCX 和 PDF 格式' });
    }

    // PDF文件暂时不支持
    if (fileExt === '.pdf') {
      return res.status(400).json({ success: false, error: 'PDF格式暂不支持，请转换为DOCX后上传' });
    }

    // 验证文件大小 (50MB)
    if (req.file.size > 50 * 1024 * 1024) {
      return res.status(400).json({ success: false, error: '文件过大，最大支持50MB' });
    }

    const taskId = uuidv4().slice(0, 8);

    // 创建任务
    const task: Task = {
      taskId,
      status: 'uploaded',
      progress: 0,
      message: '文件已上传，处理中…',
      fileName,
      fileBuffer: req.file.buffer,
      createdAt: new Date(),
    };

    tasks.set(taskId, task);

    console.log(`[${taskId}] 新任务创建: ${fileName}, 大小: ${req.file.size} 字节`);

    // 启动异步处理
    processFile(taskId).catch(err => {
      console.error(`[${taskId}] 处理失败:`, err);
      task.status = 'failed';
      task.message = '处理失败';
    });

    res.json({
      success: true,
      task_id: taskId,
      status: 'uploaded',
      progress: 0,
      message: '文件已上传，处理中…',
    });
  } catch (error) {
    console.error('上传错误:', error);
    res.status(500).json({ success: false, error: '服务器内部错误' });
  }
});

/**
 * 查询任务状态
 */
router.get('/api/status/:taskId', (req: Request, res: Response) => {
  const { taskId } = req.params;
  const task = tasks.get(taskId);

  if (!task) {
    return res.status(404).json({ success: false, error: '任务不存在' });
  }

  res.json({
    success: true,
    task_id: task.taskId,
    status: task.status,
    progress: task.progress,
    message: task.message,
  });
});

/**
 * 下载处理后的文件
 */
router.get('/api/download/:taskId', (req: Request, res: Response) => {
  const { taskId } = req.params;
  const task = tasks.get(taskId);

  if (!task) {
    return res.status(404).json({ success: false, error: '任务不存在' });
  }

  if (task.status !== 'completed') {
    return res.status(400).json({ success: false, error: '任务尚未完成' });
  }

  if (!task.resultBuffer || task.resultBuffer.length === 0) {
    return res.status(500).json({ success: false, error: '处理结果为空' });
  }

  const outputFileName = task.fileName.replace(/\.[^/.]+$/, '') + '_formatted.docx';
  const buffer = task.resultBuffer;

  console.log(`[${taskId}] 下载: ${outputFileName}, ${buffer.length} 字节`);

  res.setHeader('Content-Type', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document');
  res.setHeader('Content-Disposition', `attachment; filename="${encodeURIComponent(outputFileName)}"`);
  res.setHeader('Content-Length', buffer.length.toString());
  res.end(buffer);
});

/**
 * 健康检查
 */
router.get('/health', (req: Request, res: Response) => {
  res.json({
    status: 'ok',
    service: 'express-api',
    timestamp: new Date().toISOString(),
  });
});

/**
 * 全局错误处理
 */
router.use((err: Error, req: Request, res: Response, next: NextFunction) => {
  console.error('服务器错误:', err);
  res.status(500).json({
    success: false,
    error: err.message || 'Internal server error',
  });
});

export default router;
