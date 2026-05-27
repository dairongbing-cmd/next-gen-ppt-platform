# project_progress.md — 次世代 AI PPT 生成平台状态看板

## Core Guardrails (核心红线守则)

1. **True DrawingML 原生导出**：严禁截图转存或单页大图拼凑。导出的 .pptx 必须是由真实形状、原生文本框和级联入场动画构成的 100% 可编辑文件。
2. **两阶段多模态配图**：必须严格执行"10张网图 → 本地 CLIP 筛至3张 → Claude Vision 精选1张"的过滤逻辑。严禁直接取第一张，严禁将10张全部丢给云端。
3. **PPTist 视觉安全规范**：非 16:9 图片必须应用中心等比例裁剪填充（Cover 模式）。全屏背景图（封面/过渡页）上方叠加 30%~50% 透明主题色蒙层；内容内嵌插图（split_text_image / 多列卡片）绝对禁止叠加蒙层，保持图片原本高清明亮。
4. **动态上下文锚定**：每次成功完成子任务或修复 Bug 后，必须自发更新本文件。

---

## Task Board

### 阶段一：源码解构、记忆锚定与环境初始化
- [x] 创建项目目录结构与 reference/ 目录
- [x] 克隆 ppt-master（hugohe3/ppt-master）
- [x] 克隆 presenton（presenton/presenton）
- [x] 克隆 PPTist（pipipi-pikachu/PPTist）
- [x] 梳理 ppt-master 核心架构与入口文件
- [x] 本地验证 ppt-master 可运行并生成默认 PPT 产物
- [x] 建立 project_progress.md 状态看板

### 阶段二：后端现代化 API 改造与流式设计
- [x] 初始化 FastAPI 后端项目骨架
- [x] 封装 ppt-master 核心编译管线为 API 可调用模块
- [x] 实现 /api/v1/presentations/stream SSE 流式接口
- [x] Swagger 文档可测试验证

### 阶段三：混合多模态图像管线与排版美化落地
- [x] 重写 image_processor.py（批量检索 + CLIP 初筛 + Claude 决赛 + Cover 蒙层）
- [x] 安装并预加载本地 sentence-transformers CLIP-ViT-B-32 模型
- [x] 集成 Pexels/Pixabay API 批量检索
- [x] 集成 Claude 3.5 Sonnet Vision API 决赛打分
- [x] 实现 PPTist 规范 Cover 裁剪与半透明蒙层算法
- [x] 重构排版布局系统 — 分离全屏背景图与内容内嵌插图
  - [x] 扩展大纲 layout_type schema：cover / transition / text_only / split_text_image / multi_column_cards / ending
  - [x] 新增 apply_inline_layout()：无蒙层局部插图区域裁剪
  - [x] 新增 split_text_image 模板（左文右图 / 右文左图，插图区域 520×400）
  - [x] 新增 multi_column_cards 模板（卡片网格，每卡可选 header 图 300×170）
  - [x] 全屏背景+蒙层仅限 cover / transition 或 use_as_background: true
  - [x] 向前兼容旧 type 字段自动映射至新 layout_type
  - [x] LLM 系统提示词升级为 layout_type + image_keyword 驱动
  - [x] 新增 4 种高级排版布局（timeline / comparison / metric_cards / swot_matrix）— 深度参考 ppt-master 原生模板设计资产
  - [x] LLM System Prompt 智能路由升级：根据用户输入信号自动映射至新布局

### 阶段四：前端现代化双栏工作台搭建与联调
- [x] 初始化 Next.js + Tailwind CSS + Shadcn UI 项目
- [x] 实现左侧参数控制区面板
- [x] 实现右侧 svg-pan-zoom 全屏预览画布
- [x] 编写前端 EventSource SSE 流式接收逻辑
- [x] 实现一键下载 .pptx 导出按钮
- [x] 前后端联调测试

### 阶段五：高级能力封装与 Docker 一键部署
- [ ] 前端封装母版复刻与可视化注解修改 UI
- [ ] 编写 Dockerfile
- [ ] 编写 docker-compose.yml
- [ ] 验证全新环境一键部署

---

## Current Focus

**当前阶段**：阶段五 — 模板库丰富化 → 准备 Docker 化部署

**最近完成**：Template Enrichment — 深度参考 ppt-master 原生设计资产，新增 4 种高级排版
- 新增 layout_type：timeline（时间线）、comparison（两栏对比）、metric_cards（大数字指标卡）、swot_matrix（四象限分析）
- 从 ppt-master 提取核心设计规范：60-30-10 色彩法则、克制几何装饰（opacity 0.02-0.15）、比例驱动排版、11 种布局模式库
- LLM System Prompt 升级至 10 种布局 + 智能路由规则（关键词信号 → 布局映射）
- 紧急 Bug 修复：状态污染（slide_data 脏键清除）+ rgba 蒙层（glassmorphism light 纯色化）+ 全分辨率下载
- 当前布局总数：10（cover / transition / text_only / split_text_image / multi_column_cards / timeline / comparison / metric_cards / swot_matrix / ending）

**当前任务**：Docker 化部署，docker-compose up 一键启动全栈

**技术全景文档**：详见 [PROJECT_SUMMARY.md](./PROJECT_SUMMARY.md) — 含架构图、双模型配图流程图、核心 Bug 修复记录、待完成优化项

**如何启动：**
```bash
# 终端 1: 后端
cd backend && python3 server.py --port 8000

# 终端 2: 前端
cd frontend && npm run dev -- -p 3000
```
打开 http://localhost:3000 即可使用。

---

## 架构笔记

### ppt-master SVG-to-PPTX 管线
```
SVG 文件 
  → use_expander (展开 <use> 图标占位符)
  → tspan_flattener (展平 <tspan>)
  → drawingml_converter (SVG 元素 → DrawingML 分发)
    → drawingml_elements (逐个元素转 OOXML)
    → drawingml_styles (样式/特效 XML)
    → drawingml_paths (路径几何转换)
  → pptx_builder (ZIP 打包 + 关系 + 动画 + 导出)
  → 最终 .pptx
```

### 图片处理现有资产
- `image_search.py` — 图库搜索（已有 Pexels/Pixabay/Openverse provider）
- `image_gen.py` — AI 图片生成（多 backend）
- `crop_images.py` / `fix_image_aspect.py` — 裁剪与比例修复
- `image_backends/` — 12+ 生成 API backend
- `image_sources/` — 4 个图库 provider

**结论**：阶段三无需从零开始，可复用现有 image_search.py 和 image_sources/，重点新增 CLIP 本地筛选 + Claude Vision 决赛 + PPTist 蒙层逻辑。
