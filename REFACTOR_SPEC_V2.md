# 架构演进与硬核重构规范 (V2)

## 一、 重构核心目标
将现有的“单次 Prompt 直出管线”全面升级为“状态机驱动的多阶段人类协同（Human-in-the-Loop, HITL）工业级 PPT 生成管线”。深度融合 ppt-master 的严谨策略门禁与本项目的高性能 Web 流式架构。

---

## 二、 核心重构任务清单

### 任务 1：后端多阶段状态机设计 (FastAPI)
1. 修改后端核心控制流，引入状态追踪机制（State Machine），将生成链路拆分为以下阶段：
   - **Phase 0 (源输入归一化)**：支持纯文本 Prompt，同时新增文档解析器存根（Stub），支持 PDF/DOCX/URL 输入，统一利用工具层将其规一化为标准 Markdown。
   - **Phase 1 (策略与大纲生成)**：触发 Strategist Agent，生成大纲 JSON，并包含核心八项设计参数：画布比例、页数、目标受众、视觉风格、配色方案(60-30-10)、图标库、排版趋势、图片行为。
   - **拦截点 1 (HITL 确认)**：后端挂起并等待。必须暴露接口接收前端对大纲和八项参数的二次修改与最终确认。
   - **Phase 2 (流式单页执行)**：确认后进入自由排版/安全模板双轨引擎，以 NDJSON 或特定事件流形式，**逐页（Page-by-Page）**向前端实时推送生成的单页数据与配图状态。
   - **Phase 3 (质量门与 DrawingML 编译)**：在交付下载前触发 SVG 纯净度审计，最终调用 `ppt_pipeline.py` 进行原生编译。

### 任务 2：排版与设计系统融合 (Dual-Track Layout)
1. **双轨排版机制**：
   - **安全轨**：保留当前项目的 `cover`, `transition`, `text_only`, `split_text_image`, `multi_column_cards` 固定 SVG 模板组件。
   - **自由轨**：复刻 ppt-master 的 `Primary + Modifier` 级联推导法则。允许大模型输出内容权重比例（如 `weight: [0.3, 0.7]`），通过后端几何几何排版计算器动态算轴并实时拼装 SVG。
2. **上下文锁 (`spec_lock`)**：在 Phase 2 循环生成多页时，强制每一页的渲染器读取 Phase 1 用户锁定的配色与字号数值字典，彻底免疫超 10 页长幻灯片的视觉漂移。

### 任务 3：多模态图片管线升级（流式透出与手动平替）
1. **实时配图日志事件**：
   - 保留原有的 10 → 3 → 1 级联过滤管线（Pexels/Pixabay 检索 → 本地 CLIP 粗筛 → Vision 大模型决赛）。
   - 在配图过程中，向前端流式接口实时发送配图快照事件：`image_pool_fetched`（推送前 10 张图 URL） -> `clip_scored`（亮起前 3 强绿框） -> `vision_finalist`（推送最终胜出图及评审理由）。
2. **手动平替接口**：
   - 后端新增 `PATCH /api/slides/replace-image` 路由。允许前端传入 `page_index` 和用户选中的备选图片 URL，直接覆盖该页 SVG 内对应的 Base64/图片节点，绕过大模型实现秒级人工换图。

### 任务 4：前端 UI/UX 重构 (Next.js + SSE)
1. **双栏控制面板改造**：
   - 左侧面板改造成“多阶段导向向导 UI”：阶段一呈现文本/文件输入框；点击生成后转入阶段二“大纲与八项参数（配色/风格）二次确认画布”；用户点击确认后激活生成。
   - 右侧全屏画布预览区必须支持**逐页增量渲染反馈**。接收到单页 `slide_page_complete` 事件后，实时在画布中动态插入该页 SVG，并将视图自动聚焦聚焦到当前最新的页面。
2. **弹出式图片复盘面板**：
   - 当用户在画布上点击任意页面插图时，唤起一个弹出层（Modal），展示 Phase 2 中被淘汰的其余 9 张高清候选图（附带 CLIP 分数）。用户点击任意一张，直接触发后端手动平替接口，实现所见即所得。

### 任务 5：SVG 编译工程质量门 (SVGQualityChecker)
1. 在 `backend/utils/` 下新建 `svg_quality_checker.py`。
2. 在调用 `create_pptx_with_native_svg()` 前强制运行该审计模块：
   - 正则级硬性过滤 DrawingML 无法编译的非法标签（如 `<mask.*?>`、`<foreignObject.*?>`）。
   - 自动将 inline CSS styles 转换为标准的 presentation attributes（如将 `style="fill: #ff0000"` 自动平替为 `fill="#ff0000"`）。
   - 对 `<tspan>` 节点执行扁平化清洗，防止由于长文本未闭合导致 PPTX 压缩包损坏。

### 任务 6：增量与性能隐线优化
1. **增量局部更新机制（Slide Diff Engine）**：如果用户仅修改了第 $N$ 页的大纲或平替了图片，二次生成时后端需通过 `page_hash` 校验，仅对发生变动的幻灯片单页调用大模型与配图管道，其余未变动页面直接命中内存缓存，实现秒级热更新。
2. **Prompt Caching 友好架构**：在多轮 HITL 确认中，确保底座大纲和历史长文本的 Prompt 结构具备一致性，以最大化命中 DeepSeek/Claude 的云端提示词缓存，削减 90% 的多轮对话 Token 资费。
3. **品牌色彩自动提取器**：在输入 URL/PDF 时，预留一个色彩分析提取类，自动抓取源网页/源文档的 Dominant Color（主导色），并将其作为推荐调色板自动填充到 Phase 1 的八项确认面板中。