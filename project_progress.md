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

### 阶段六：REFACTOR_SPEC_V2 架构升级（状态机驱动的多阶段 HITL 管线）
- [x] **Task 1：后端多阶段状态机设计**
  - [x] 数据模型层：SessionPhase 枚举、DesignSpec（8 项设计参数）、PresentationSession、CreateSessionRequest、OutlineConfirmRequest、SlideImageReplaceRequest
  - [x] SSE 事件线扩展：6 种新事件类型（outline_ready、awaiting_confirmation、slide_page_complete、image_pool_fetched、clip_scored、vision_finalist）
  - [x] 核心状态机引擎（state_machine.py）：内存会话存储、阶段转换守卫、asyncio.Event HITL 挂起/唤醒
  - [x] Phase 0 文档解析器（document_parser.py）：文本直通 + PDF/DOCX/URL 解析器存根
  - [x] Phase 1 策略 Agent（strategist.py）：大纲 JSON + 60-30-10 配色智能推荐 + 8 项设计参数
  - [x] API 路由扩展：7 条新 V2 端点（session/create、confirm、reject、stream、status、delete、replace-image）
  - [x] content_generator.py 新增 render_slides_batch()：spec_lock 上下文锁定 + 逐页 SSE 渲染
- [x] **Task 2：排版与设计系统融合 (Dual-Track Layout)**
  - [x] 新建 layout_engine.py：几何排版计算器，支持 8 种布局方向（horizontal/vertical/sidebar_left/sidebar_right/golden_ratio/centered/grid_2x2/top_title_body），权重比例→像素坐标自动推导
  - [x] 升级 svg_templates.py：全部 10 个模板函数 + render_slide() 接受 spec_lock 参数；_resolve_palette() 实现 60-30-10 配色覆盖；_resolve_font() 实现 typography_trend 字体切换
  - [x] 新增 free_layout_slide() 模板：调用 layout_engine 动态计算区域坐标，渲染 Region 矩形/文本/图片
  - [x] 新增 _fetch_free_layout_images()：自由轨图片区域逐 region 配图
  - [x] 升级 strategist.py 系统提示词：新增 free_layout 类型 + 路由规则
  - [x] content_generator.py：_FREE_LAYOUT 分发类 + spec_lock 全线透传至 render_slide()
- [x] **Task 3：多模态图片管线升级（流式透出与手动平替）**
  - [x] PresentationSession 新增 image_pools（页→10原始候选）、image_pipeline_state（管线阶段追踪）、page_hashes（增量热更新哈希）
  - [x] SVG 图像节点 ID 锚定：全部 <image> 标签带确定性 ID（slide-{n}-img-bg/inline/card-{i}/region-{i}），layout_engine 同步更新
  - [x] 新增 _run_image_pipeline_streaming()：10→3→1 异步生成器，每阶段广播 SSE 事件（image_pool_fetched → clip_scored → vision_finalist）
  - [x] render_slides_batch() 接入流式管线：full_bleed/inline 布局使用流式版本，自动缓存到 session.image_pools
  - [x] PATCH /session/{id}/slides/replace-image 完整实现：下载新图→转 base64→正则精准替换 href→更新 page_hash→返回完整 SVG
  - [x] state_machine 新增 set_pipeline_state()、set_page_hash()、get_page_hash()
- [x] **Task 4：前端 UI/UX 重构 (Next.js + SSE)**
- [ ] **Task 5：SVG 编译工程质量门 (SVGQualityChecker)**
- [ ] **Task 6：增量与性能隐线优化**

---

## Current Focus

**当前阶段**：阶段六 — REFACTOR_SPEC_V2 架构升级（状态机驱动的多阶段 HITL 管线）

**最近完成**：Task 1 后端多阶段状态机设计（2026-05-27）
- 新建 4 个模块：state_machine.py（核心状态机引擎）、document_parser.py（Phase 0 输入归一化）、strategist.py（Phase 1 策略 Agent）
- 修改 3 个模块：presentation.py（+6 个状态机模型）、sse.py（+6 种 V2 事件类型）、presentations.py（+7 条 V2 路由）
- 新增 render_slides_batch()：spec_lock 上下文锁定机制，Phase 2 逐页 SSE 渲染执行器
- 状态机五阶段流转：Phase 0（输入归一化）→ Phase 1（策略生成）→ HITL 拦截 → Phase 2（逐页流式）→ Phase 3（编译交付）
- 7 条新 V2 API：session/create、confirm、reject、stream、status、delete、slides/replace-image
- 18 条路由总量（11 条 legacy + 7 条 V2），全部导入验证通过

**最近完成**：Task 3 多模态图片管线升级（2026-05-27）
- PresentationSession 扩展 3 个新字段：image_pools、image_pipeline_state、page_hashes
- 全部 SVG <image> 标签锚定确定性 ID（slide-{n}-img-bg/inline/card-{i}/region-{i}）
- 新增 _run_image_pipeline_streaming() 异步生成器：10→3→1 每阶段广播 SSE 事件
- PATCH replace-image 路由：正则级精准 href 替换 + base64 转码 + 哈希热更新
- state_machine 新增 set_pipeline_state()、set_page_hash()、get_page_hash()

**当前任务**：Task 5 — SVG 编译工程质量门 (SVGQualityChecker)

**最近完成**：Task 4 前端 UI/UX 重构（2026-05-27）
- 新增 5 个 V2 API 函数到 api.ts：sessionCreate、sessionConfirm、sessionReject、sessionStatus、sessionDelete、replaceImage
- 全面升级 useSSE.ts：新增 6 种 V2 事件类型（outline_ready、awaiting_confirmation、slide_page_complete、image_pool_fetched、clip_scored、vision_finalist）、多阶段向导状态（WizardStep）、V2 session connect 方法
- 重构 ControlPanel.tsx：4 步向导 UI（Step 1 输入 → Step 2 大纲确认 + 60-30-10 配色预览 → Step 3 流式进度 + 日志尾 → Step 4 完成 + 下载）
- 新建 ImageOverrideModal.tsx：5 列网格候选图复盘面板，CLIP 分数标识、当前胜出/TOP3 绿框高亮，一键触发 PATCH replace-image
- 升级 PreviewCanvas.tsx：支持 V2 幻灯片数据合并渲染，SVG <image> 元素点击检测与事件委托
- 重写 page.tsx：V2 完整流程编排（sessionCreate → outline review → confirm → SSE stream → image override），React.memo + page_hash 增量热更新
- npm run build 编译 + TypeScript 类型检查全部通过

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
