# PROJECT_SUMMARY.md — 次世代 AI PPT 生成平台技术全景

> **最后更新**: 2026-05-27  
> **项目阶段**: 阶段一至四已完成，排版布局系统重构已交付，准备进入阶段五（Docker 部署）

---

## 一、技术架构总览

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Frontend (Next.js 16)                       │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────────────┐ │
│  │ ControlPanel │  │ SettingsPanel│  │      PreviewCanvas        │ │
│  │  · prompt    │  │  · 5 LLM    │  │  · SVG 16:9 实时渲染      │ │
│  │  · style     │  │  · 2 Vision │  │  · 幻灯片翻页 / 日志面板  │ │
│  │  · imageMode │  │  · Pexels   │  │  · .pptx 一键下载         │ │
│  │  · nSlides   │  │  · Pixabay  │  │                           │ │
│  └──────┬───────┘  └──────┬───────┘  └─────────────┬─────────────┘ │
│         │                 │                         │               │
│         └─────────┬───────┘                         │               │
│                   │  localStorage                   │               │
│                   │  "ppt_platform_settings"        │               │
│                   ▼                                 │               │
│            page.tsx                                │               │
│            streamUrl() ───── HTTP GET ─────────────┘               │
│            EventSource ←── SSE stream ─────────────┘               │
└───────────────────┬─────────────────────────────────────────────────┘
                    │  SSE (text/event-stream)
                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        Backend (FastAPI)                             │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │              /api/v1/presentations/stream                     │  │
│  │                                                                │  │
│  │  Phase 1: Content Generation          Phase 2: PPTX Compile   │  │
│  │  ┌──────────────────────┐            ┌────────────────────┐   │  │
│  │  │ content_generator.py │            │   ppt_pipeline.py   │   │  │
│  │  │                      │            │                    │   │  │
│  │  │ 1. LLM → JSON 大纲  │            │ SVG → DrawingML    │   │  │
│  │  │ 2. [可选] 配图管线   │            │ 编译为原生 .pptx   │   │  │
│  │  │ 3. SVG 模板渲染     │            │                    │   │  │
│  │  │ 4. 写入项目目录     │            │                    │   │  │
│  │  └──────────┬───────────┘            └────────────────────┘   │  │
│  │             │                                                   │  │
│  │             ▼                                                   │  │
│  │  ┌──────────────────────────────────────────────────────────┐  │  │
│  │  │               Image Pipeline (可选)                       │  │  │
│  │  │  10 candidates ──→ CLIP 筛至 3 ──→ Vision 精选 1        │  │  │
│  │  │       ↑                    ↑                ↑             │  │  │
│  │  │  Pexels+Pixabay     CLIP-ViT-B-32    Claude/GPT-4V/...   │  │  │
│  │  │                     (本地推理)        (云端打分)           │  │  │
│  │  │                                                            │  │  │
│  │  │  按 layout_type 分发:                                      │  │  │
│  │  │  · cover/transition → 全屏 1280×720 + 蒙层                │  │  │
│  │  │  · split_text_image → 局部 520×400 无蒙层                 │  │  │
│  │  │  · multi_column_cards → 卡片图 300×170 无蒙层             │  │  │
│  │  │  · text_only/ending → 跳过                                │  │  │
│  │  └──────────────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

### 文件清单（核心）

| 文件 | 行数 | 职责 |
|---|---|---|
| `backend/server.py` | 25 | Uvicorn 启动入口 |
| `backend/api/main.py` | 31 | FastAPI 应用工厂 + CORS |
| `backend/api/lifespan.py` | 25 | 启动时预加载 CLIP 模型 |
| `backend/api/v1/presentations.py` | 331 | 所有 API 端点（SSE 流、图片管线、设置测试） |
| `backend/models/presentation.py` | 51 | Pydantic 请求/响应模型 (15 字段) |
| `backend/models/sse.py` | 82 | SSE 事件线格式（5 种事件类型） |
| `backend/services/content_generator.py` | 682 | LLM 内容生成 + 布局感知图片调度 |
| `backend/services/image_processor.py` | 830 | 10→3→1 多模态图片管线 |
| `backend/services/svg_templates.py` | 561 | 6 种 SVG 幻灯片模板 |
| `backend/services/ppt_pipeline.py` | 136 | SVG→DrawingML→.pptx 编译 |
| `backend/utils/path_helpers.py` | 32 | 项目路径解析 |
| `frontend/src/app/page.tsx` | 132 | 主页（双标签：生成/设置） |
| `frontend/src/components/ControlPanel.tsx` | 239 | 生成参数面板（含 imageMode） |
| `frontend/src/components/SettingsPanel.tsx` | 513 | API 配置面板（8 字段 AppSettings） |
| `frontend/src/components/PreviewCanvas.tsx` | — | SVG 实时预览 + 翻页 + 下载 |
| `frontend/src/hooks/useSSE.ts` | — | EventSource SSE 流式状态管理 |
| `frontend/src/lib/api.ts` | 126 | API 客户端 + 端点 URL 构造 |

**总计: 16 个 Python 文件 (2,786 行) + TypeScript 前端 ≈ 1,500 行**

---

## 二、双模型配图逻辑流程

本项目的图片管线是两阶段多模态 AI 系统的核心示范：**本地 CLIP 模型** 负责大规模粗筛，**云端 Vision LLM** 负责精细化决赛，两者各司其职。

### 2.1 10→3→1 过滤协议

```
用户主题: "2025 AI 行业发展趋势"
              │
              ▼
┌──────────────────────────────────────────────────────────────────┐
│  Stage 1: 批量检索 (10 candidates)                              │
│  ┌─────────────┐  ┌─────────────┐                               │
│  │   Pexels    │  │   Pixabay   │  ← 并发请求，< 2s             │
│  │   5 results │  │   5 results │                               │
│  └──────┬──────┘  └──────┬──────┘                               │
│         └────────┬───────┘                                      │
│                  ▼                                               │
│         10 个候选 (交叉去重、提供商交错)                          │
└──────────────────────┬───────────────────────────────────────────┘
                       ▼
┌──────────────────────────────────────────────────────────────────┐
│  Stage 2: 本地 CLIP 评分 (10 → 3)                               │
│                                                                  │
│  CLIP-ViT-B-32 (sentence-transformers, ~600MB)                  │
│  在服务器本地 CPU/GPU 上推理，不上传任何图片到云端                   │
│                                                                  │
│  text_embed("AI technology trends")                              │
│        ×                                                        │
│  image_embed(thumbnail_1, thumbnail_2, ..., thumbnail_10)       │
│        ↓                                                        │
│  cosine_similarity → [0.87, 0.72, 0.68, 0.51, ...]              │
│        ↓                                                        │
│  top 3 进入决赛                                                  │
└──────────────────────┬───────────────────────────────────────────┘
                       ▼
┌──────────────────────────────────────────────────────────────────┐
│  Stage 3: 多提供商 Vision 决赛 (3 → 1)                           │
│                                                                  │
│  ┌──────────┬──────────┬──────────┬──────────┬──────────┐       │
│  │  Claude  │  GPT-4V  │  Qwen-VL │ GLM-4V   │ DeepSeek │       │
│  │ Sonnet   │ (OpenAI) │  (阿里)  │  (智谱)  │          │       │
│  └──────────┴──────────┴──────────┴──────────┴──────────┘       │
│                                                                  │
│  评估标准:                                                       │
│  1. 视觉清晰度 — 无干扰性杂乱元素                                  │
│  2. 文本安全区域 — 有足够负空间容纳白色文字叠加层                     │
│  3. 现代美学 — 适合专业演示文稿                                    │
│  4. 色彩兼容性 — 与深色半透明蒙层搭配协调                            │
│                                                                  │
│  指数退避重试 (2^attempt 秒, max 4 次) 处理 429 限流              │
└──────────────────────┬───────────────────────────────────────────┘
                       ▼
┌──────────────────────────────────────────────────────────────────┐
│  Stage 4: 排版布局 (按 layout_type 分发)                          │
│                                                                  │
│  ┌─────────────────────┐  ┌──────────────────────────────────┐  │
│  │ Full-Bleed 全屏背景  │  │ Inline 局部内嵌插图               │  │
│  │ (cover / transition)│  │ (split_text_image / cards)       │  │
│  │                     │  │                                  │  │
│  │ apply_pptist_layout │  │ apply_inline_layout              │  │
│  │ · Cover crop 16:9  │  │ · Cover crop to target W×H       │  │
│  │ · Resize 1280×720  │  │ · Resize to exact pixels         │  │
│  │ · + 主题色蒙层 40%  │  │ · NO overlay (保持高清明亮)       │  │
│  │ · Base64 PNG       │  │ · Base64 PNG                     │  │
│  └─────────────────────┘  └──────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

### 2.2 提供商矩阵

| 提供商 | 内容 LLM | Vision LLM | 协议 |
|---|---|---|---|
| Claude (Anthropic) | Sonnet 4.6 | Sonnet 4.6 | Anthropic SDK |
| OpenAI | GPT-4o | GPT-4o | OpenAI SDK |
| DeepSeek | deepseek-chat | deepseek-chat | OpenAI-compat |
| 通义千问 (阿里) | qwen-max | qwen-vl-max | OpenAI-compat (DashScope) |
| GLM-4 (智谱) | glm-4 | glm-4v | OpenAI-compat (BigModel) |

| 图库 | API | 功能 |
|---|---|---|
| Pexels | api.pexels.com/v1/search | 横向、大尺寸 |
| Pixabay | pixabay.com/api | 横向、SafeSearch |

---

## 三、布局类型系统 (Layout Type System)

### 3.1 架构设计

```
                    ┌──────────────────┐
                    │  LLM 输出 outline │
                    │  {               │
                    │   "layout_type": │
                    │    "split_text_" │
                    │    image",       │
                    │   "image_keyword":│
                    │    "lotus flower" │
                    │  }               │
                    └────────┬─────────┘
                             │
                    ┌────────▼─────────┐
                    │ _resolve_layout_ │
                    │ type(slide_data) │
                    │                  │
                    │ 新的 layout_type │
                    │ 或旧 type 字段   │
                    │ 自动映射          │
                    └────────┬─────────┘
                             │
         ┌───────────────────┼───────────────────┐
         ▼                   ▼                   ▼
┌─────────────────┐ ┌───────────────┐ ┌─────────────────┐
│ _FULL_BLEED     │ │ _INLINE_IMAGE │ │ _NO_IMAGE       │
│ _LAYOUTS        │ │ _LAYOUTS      │ │ _LAYOUTS        │
│                 │ │               │ │                 │
│ cover           │ │ split_text_   │ │ text_only       │
│ transition      │ │   image       │ │ ending          │
│                 │ │               │ │                 │
│ 全屏图片+蒙层    │ │ 局部插图无蒙层 │ │ 无图片          │
└────────┬────────┘ └───────┬───────┘ └────────┬────────┘
         │                   │                   │
         ▼                   ▼                   ▼
┌─────────────────┐ ┌───────────────┐ ┌─────────────────┐
│ apply_pptist_   │ │ apply_inline_ │ │ 跳过图片管线     │
│ layout()        │ │ layout()      │ │                 │
│                 │ │               │ │ 纯色背景         │
│ cover_slide()   │ │ split_text_   │ │ content_slide() │
│ divider_slide() │ │ image_slide() │ │ ending_slide()  │
│                 │ │               │ │                 │
│                 │ │ _CARD_IMAGE   │ │                 │
│                 │ │ _LAYOUTS      │ │                 │
│                 │ │               │ │                 │
│                 │ │ multi_column_ │ │                 │
│                 │ │   cards       │ │                 │
│                 │ │ 每卡独立配图   │ │                 │
└─────────────────┘ └───────────────┘ └─────────────────┘
```

### 3.2 六种布局一览

| layout_type | 图片行为 | 蒙层 | 图片尺寸 | SVG 模板函数 |
|---|---|---|---|---|
| `cover` | 全屏背景 | 主题色 40-50% (PNG 内合成) | 1280×720 | `cover_slide()` |
| `transition` | 全屏背景 | 主题色 40-50% (PNG 内合成) | 1280×720 | `divider_slide()` |
| `text_only` | 无图片 | — | — | `content_slide()` |
| `split_text_image` | 局部内嵌插图 | **无蒙层** | 520×400 | `split_text_image_slide()` |
| `multi_column_cards` | 卡片头图 | **无蒙层** | 300×170 | `multi_column_cards_slide()` |
| `ending` | 无图片 | — | — | `ending_slide()` |

### 3.3 向前兼容

旧 LLM 输出若使用 `type` 字段（不包含 `layout_type`），系统自动映射：

| 旧 type | 新 layout_type |
|---|---|
| `cover` | `cover` |
| `content` | `text_only` |
| `divider` | `transition` |
| `ending` | `ending` |

若 LLM 同时输出了 `layout_type` 和 `type`，`layout_type` 优先。

---

## 四、全栈数据流 (SSE 事件协议)

### 4.1 端到端时序

```
Frontend (EventSource)                    Backend (FastAPI AsyncGenerator)
       │                                           │
       │──── GET /api/v1/presentations/stream ────→│
       │     ?prompt=xxx&n_slides=6&...            │
       │                                           │
       │←── event: response                        │
       │    data: {"type":"log","message":"..."}    │  Phase 1: Content Generation
       │←── event: response                        │
       │    data: {"type":"status","status":"..."}  │
       │←── event: response                        │
       │    data: {"type":"slide_chunk",...}        │  (可选) 图片管线日志
       │                                           │
       │←── event: response                        │  Phase 2: PPTX Compile
       │    data: {"type":"slide_chunk",...}        │  ppt-master 编译
       │                                           │
       │←── event: response                        │
       │    data: {"type":"complete",               │
       │           "pptx_url":"/download/xxx.pptx"} │
       │                                           │
       │──── GET /download/xxx.pptx ──────────────→│  下载 .pptx
       │←── 200 application/vnd...ppt... ──────────│
```

### 4.2 SSE 事件线格式

所有事件均为命名事件 `event: response`，payload 为 JSON：

```
event: response
data: {"type":"<type>", ...fields}

```

五种事件类型：

| type | 关键字段 | 含义 |
|---|---|---|
| `status` | `status: str` | 人类可读的进度消息 |
| `log` | `message: str`, `level: str` | 信息/警告日志 |
| `slide_chunk` | `slide_index: int`, `total_slides: int`, `svg_content: str` | 一页 SVG 幻灯片 |
| `error` | `detail: str` | 致命错误，流终止 |
| `complete` | `pptx_url: str`, `slide_count: int` | 生成成功，提供下载 URL |

另外在独立图片管线端点中有 `image_ready` 事件（含 `base64_svg_embed`, `css_overlay` 等字段）。

---

## 五、核心 Bug 修复记录

### 5.1 SSE onerror 覆盖真实错误信息

**症状**: 前端总是显示 "Connection lost. The server may have stopped."，即使后端返回了真实的 401 认证错误。

**根因**: SSE `EventSource.onerror` 在流关闭时总会触发，覆盖了之前从 `error` SSE 事件中设置的正确错误消息。

**修复** (`useSSE.ts`): 引入 `terminalRef` 模式。当收到 `error` 或 `complete` SSE 事件时，设置 `terminalRef.current = true`。在 `onerror` 处理器中检查此标志——如果已收到终端事件，不再覆盖错误消息。

```typescript
case "error":
  terminalRef.current = true;
  setError(data.detail);
  break;
// ...
es.onerror = () => {
  if (!terminalRef.current) {
    setError("Connection lost. The server may have stopped.");
  }
};
```

### 5.2 Python 异步生成器无法使用 return value

**症状**: `generate_slide_content()` 需要向调用方返回生成的 `project_dir` 路径，但 Python 异步生成器不支持 `return value`（PEP 618 已推迟）。

**修复** (`content_generator.py`): 使用可变列表 `_result: list[Path]` 作为输出参数。生成器在完成前向列表 append 路径，调用方通过检查 `if not result:` 来判断是否成功。

```python
async def generate_slide_content(..., _result: list[Path] | None = None):
    # ... yield events ...
    if _result is not None:
        _result.append(project_dir)

# 调用方:
result: list[Path] = []
async for event in generate_slide_content(..., _result=result):
    yield event
if not result:
    yield SSEErrorResponse(...).to_string()
    return
project_dir = result[0]
```

### 5.3 "万物皆背景" — 全屏背景图错误应用于所有幻灯片

**症状**: 生成的内容幻灯片（如标题为《景物描写赏析》）中，搜索到的荷花图被 16:9 强制拉满铺底，导致每页 PPT 看起来都像封面，结构单一。

**根因**: 旧代码在 `content_generator.py` 的幻灯片渲染循环中，对所有 `type == "content"` 的幻灯片一律调用 `apply_pptist_layout()`（全屏裁剪 + 半透明蒙层），且 SVG 模板没有局部插图的概念。

**修复**: 引入完整的布局类型系统（6 种 layout_type），详见第三节。关键变更：

1. **LLM 系统提示词** — 从 `type: content/divider` 升级为 `layout_type: cover/transition/text_only/split_text_image/multi_column_cards` + `image_keyword`
2. **SVG 模板** — 新增 `split_text_image_slide()` 和 `multi_column_cards_slide()`，图片放在局部区域而非全屏
3. **图片处理** — 新增 `apply_inline_layout()` 函数，对局部插图做精确尺寸裁剪，**不加蒙层**
4. **调度逻辑** — `_FULL_BLEED_LAYOUTS` / `_INLINE_IMAGE_LAYOUTS` / `_CARD_IMAGE_LAYOUTS` / `_NO_IMAGE_LAYOUTS` 四类分发
5. **双重蒙层防御** — `cover_slide()`/`divider_slide()` 不再在 PNG 已有蒙层的情况下额外叠加 SVG `<rect>` 蒙层

---

## 六、API 端点全览

| 方法 | 端点 | 功能 |
|---|---|---|
| `GET` | `/health` | 健康检查 |
| `GET` `POST` | `/api/v1/presentations/stream` | 主 SSE 流：内容生成 + PPTX 编译 |
| `GET` `POST` | `/api/v1/presentations/image-pipeline` | 独立图片管线 SSE 流 |
| `GET` | `/api/v1/presentations/download/{filename}` | 下载生成的 .pptx |
| `POST` | `/api/v1/presentations/settings/test-connection` | 测试内容 LLM 连通性 |
| `POST` | `/api/v1/presentations/settings/list-models` | 获取内容 LLM 模型列表 |
| `POST` | `/api/v1/presentations/settings/test-vision` | 测试 Vision LLM 连通性 |
| `POST` | `/api/v1/presentations/settings/list-vision-models` | 获取 Vision LLM 模型列表 |
| `POST` | `/api/v1/presentations/settings/test-pexels` | 测试 Pexels API Key |
| `POST` | `/api/v1/presentations/settings/test-pixabay` | 测试 Pixabay API Key |

---

## 七、前端架构笔记

### 7.1 组件树

```
page.tsx (Home)
├── 左侧边栏 (420px)
│   ├── 标签: "生成" | "设置"
│   ├── ControlPanel
│   │   ├── 内容设置卡片 (prompt + 页数滑块 + 语言)
│   │   ├── 风格与基调卡片 (设计风格 + 语气 + 配图模式)
│   │   ├── 模型配置卡片 (只读状态)
│   │   └── "开始生成" 按钮
│   └── SettingsPanel
│       ├── 内容生成模型卡片 (5 提供商 + API Key + 模型列表)
│       ├── 配图视觉模型卡片 (5 提供商 + API Key + 模型列表)
│       ├── Pexels 图库卡片 (API Key + 测试)
│       ├── Pixabay 图库卡片 (API Key + 测试)
│       └── 保存所有配置 按钮
│
└── 右侧主区域
    └── PreviewCanvas
        ├── 工具栏 (翻页 / 下载 / 日志切换)
        ├── SVG 16:9 渲染区 (dangerouslySetInnerHTML)
        ├── 状态栏 (脉冲指示器 + 状态文本)
        └── 日志面板 (颜色编码: 红/黄/绿)
```

### 7.2 状态持久化

`localStorage` key `"ppt_platform_settings"` — 序列化的 `AppSettings`:

```typescript
interface AppSettings {
  provider: string;        // 内容 LLM
  apiKey: string;          // 内容 LLM Key
  model: string;           // 内容 LLM 模型名
  visionProvider: string;  // Vision LLM
  visionApiKey: string;    // Vision Key
  visionModel: string;     // Vision 模型名
  pexelsApiKey: string;    // Pexels Key
  pixabayApiKey: string;   // Pixabay Key
}
```

---

## 八、待完成优化项

### 阶段五：Docker 一键部署

- [ ] 前端封装母版复刻与可视化注解修改 UI
- [ ] 编写 `Dockerfile`（后端 Python + 前端 Node.js 多阶段构建）
- [ ] 编写 `docker-compose.yml`（backend + frontend 服务编排）
- [ ] 验证全新环境 `docker compose up` 一键启动

### 架构优化建议

| 优先级 | 项目 | 说明 |
|---|---|---|
| 高 | 图片管线并行化 | 当前多张幻灯片串行配图，可改为并行搜索+CLIP阶段，Vision 决赛串行（避免 API 限流） |
| 高 | SVG 模板丰富化 | 当前 6 种模板，可扩展更多布局变体（时间线、对比表、数据卡片等） |
| 中 | 图片缓存层 | CLIP 评分结果和已处理图片可缓存到磁盘，避免同一关键词重复搜索 |
| 中 | LLM 输出校验 | 增加 JSON Schema 校验，确保 LLM 输出的 layout_type 在合法集合内 |
| 中 | 前端 Dark/Light 主题切换 | 当前强制 dark 模式，可添加主题切换开关 |
| 低 | WebSocket 替代 SSE | 大数据量场景下 WebSocket 双向通信更灵活 |
| 低 | 幻灯片动画支持 | ppt-master 支持级联入场动画，前端可添加动画预览 |

---

## 九、环境与依赖

| 组件 | 版本/规格 |
|---|---|
| Python | 3.10+ |
| Node.js | 18+ (实际使用 v22.22.3) |
| FastAPI | — (via uvicorn) |
| PyTorch | — (CLIP-ViT-B-32, ~600MB 首次下载) |
| sentence-transformers | clip-ViT-B-32 |
| Anthropic SDK | — (Claude API) |
| OpenAI SDK | — (GPT-4o + 兼容协议) |
| Next.js | 16 (App Router) |
| React | 19 |
| TypeScript | 5 |
| Tailwind CSS | v4 |
| Shadcn UI | v4 (基于 @base-ui/react) |
| python-pptx + ppt-master | — (DrawingML 编译) |

### 启动命令

```bash
# 终端 1: 后端
cd backend && python3 server.py --port 8000 --reload

# 终端 2: 前端
cd frontend && npm run dev -- -p 3000
```

打开 http://localhost:3000，切换到「设置」配置 API Key，回到「生成」开始使用。

---

*本文档由 Claude Code 基于源代码审查、git 历史和 project_progress.md 自动生成。*
