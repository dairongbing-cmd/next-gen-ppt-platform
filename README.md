# Next-Gen AI PPT Platform

次世代 AI 幻灯片生成引擎 — 输入主题，自动生成内容、渲染 SVG 幻灯片、编译为原生可编辑 `.pptx` 文件。

> **Not screenshots.** Every slide is real DrawingML shapes, text boxes, and layouts — fully editable in PowerPoint, Keynote, or WPS.

## How It Works

```
用户输入主题
    ↓
内容 LLM 生成结构化大纲 (JSON)
    ↓
SVG 模板系统渲染每页幻灯片 (1280×720)
    ↓
(可选) AI 智能配图 — 图库搜索 → CLIP 评分 → Vision 精选
    ↓
ppt-master 编译为原生 .pptx (DrawingML)
    ↓
浏览器下载可编辑 PPT 文件
```

## Features

- **AI 内容生成** — 支持 DeepSeek、Claude、GPT-4o、通义千问、GLM-4 五种 LLM，自动生成结构化幻灯片大纲
- **SVG 实时预览** — 4 种模板（封面/内容/分隔/结尾），4 种设计风格（杂志风/瑞士风/毛玻璃/野兽派），SSE 流式渲染
- **AI 智能配图** — Pexels/Pixabay 图库搜索 → 本地 CLIP-ViT-B-32 评分 → Vision LLM 精选 → 16:9 裁剪叠加
- **原生 .pptx 输出** — 基于 ppt-master 的 SVG-to-DrawingML 编译器，生成 100% 可编辑的 PowerPoint 文件
- **多提供商 API 管理** — 独立设置面板，连通性测试，模型列表获取，一键跳转 API Key 申请页面
- **本地持久化** — 配置自动保存到浏览器 localStorage，刷新不丢失

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI, uvicorn, httpx |
| AI / ML | PyTorch, sentence-transformers (CLIP ViT-B-32), Anthropic SDK, OpenAI SDK |
| PPTX | python-pptx + ppt-master DrawingML compiler |
| Frontend | Next.js 16, React 19, TypeScript 5 |
| UI | Tailwind CSS v4, Shadcn UI v4 |
| Streaming | Server-Sent Events (SSE) |
| Images | Pillow, numpy |

## Prerequisites

- **Python** 3.10+
- **Node.js** 18+
- **API Key** — 至少一个内容生成 LLM 的 Key（推荐 [DeepSeek](https://platform.deepseek.com/api_keys)，国内可直接注册使用）
- **可选** — [Pexels](https://www.pexels.com/api/) / [Pixabay](https://pixabay.com/api/docs/) Key（AI 配图功能需要）

## Quick Start

### 1. Clone

```bash
git clone https://github.com/dairongbing-cmd/next-gen-ppt-platform.git
cd next-gen-ppt-platform
```

### 2. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 server.py --port 8000 --reload
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev -- -p 3000
```

### 4. Open

浏览器打开 **http://localhost:3000**，切换到「设置」标签页配置 API Key，然后回到「生成」开始使用。

## Project Structure

```
next-gen-ppt-platform/
├── backend/
│   ├── server.py                  # uvicorn 入口
│   ├── requirements.txt           # Python 依赖
│   ├── api/
│   │   ├── main.py                # FastAPI 应用工厂 + CORS
│   │   ├── lifespan.py            # 启动时预加载 CLIP 模型
│   │   └── v1/
│   │       └── presentations.py   # SSE 流端点 + 设置端点
│   ├── models/
│   │   ├── presentation.py        # Pydantic 请求/响应模型
│   │   └── sse.py                 # SSE 事件 wire-format 模型
│   ├── services/
│   │   ├── content_generator.py   # LLM → JSON → SVG 内容生成
│   │   ├── svg_templates.py       # 4 种幻灯片 SVG 模板
│   │   ├── ppt_pipeline.py        # SVG → DrawingML → .pptx 编译
│   │   └── image_processor.py     # 图库搜索 → CLIP → Vision 配图管线
│   └── utils/
│       └── path_helpers.py        # 路径解析工具
│
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx           # 主页（生成/设置双标签）
│   │   │   └── layout.tsx         # 全局布局
│   │   ├── components/
│   │   │   ├── ControlPanel.tsx   # 生成面板（提示词/风格/基调）
│   │   │   ├── SettingsPanel.tsx  # 设置面板（API 配置/连通性测试）
│   │   │   ├── PreviewCanvas.tsx  # SVG 预览画布 + 日志面板
│   │   │   └── ui/                # Shadcn UI 组件
│   │   ├── hooks/
│   │   │   └── useSSE.ts          # SSE EventSource 状态管理
│   │   └── lib/
│   │       └── api.ts             # API 客户端 + 端点 URL 构造
│   ├── package.json
│   └── tsconfig.json
│
└── .gitignore
```

## API Endpoints

### SSE Streaming (Main Pipeline)

| Method | Endpoint | Description |
|---|---|---|
| `GET` `POST` | `/api/v1/presentations/stream` | 两阶段 SSE 流：内容生成 → PPTX 编译 |

SSE Event Types: `status` | `log` | `slide_chunk` | `error` | `complete`

Parameters:

| Param | Default | Description |
|---|---|---|
| `prompt` | — | 演示文稿主题 |
| `n_slides` | `6` | 幻灯片页数 (1–30) |
| `style` | `magazine` | 设计风格: magazine / swiss / glassmorphism / brutalist |
| `tone` | `professional` | 语气: professional / casual / educational / sales_pitch |
| `language` | `zh-CN` | 内容语言: zh-CN / en |
| `content_provider` | `claude` | 内容 LLM: claude / openai / deepseek / qwen / zhipu |
| `content_api_key` | — | 内容 LLM 的 API Key |
| `content_model` | — | 模型名覆盖（空 = 使用默认） |

### Image Pipeline (AI 配图)

| Method | Endpoint | Description |
|---|---|---|
| `GET` `POST` | `/api/v1/presentations/image-pipeline` | 10→3→1 图像搜索精选管线 |

### Settings (API 配置验证)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/presentations/settings/test-connection` | 测试内容 LLM 连通性 |
| `POST` | `/api/v1/presentations/settings/list-models` | 获取内容 LLM 可用模型列表 |
| `POST` | `/api/v1/presentations/settings/test-vision` | 测试 Vision LLM 连通性 |
| `POST` | `/api/v1/presentations/settings/list-vision-models` | 获取 Vision LLM 可用模型列表 |
| `POST` | `/api/v1/presentations/settings/test-pexels` | 测试 Pexels API Key |
| `POST` | `/api/v1/presentations/settings/test-pixabay` | 测试 Pixabay API Key |

### Other

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | 健康检查 |
| `GET` | `/api/v1/presentations/download/{filename}` | 下载生成的 .pptx |

## License

MIT
