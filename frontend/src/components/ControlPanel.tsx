"use client";

import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { Slider } from "@/components/ui/slider";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { getStoredApiKey, getStoredModel, getStoredProvider } from "@/components/SettingsPanel";
import type { WizardStep, V2SlideData } from "@/hooks/useSSE";
import type { DesignSpecData, OutlineItem } from "@/lib/api";

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface ControlPanelProps {
  // Legacy fallback
  onLegacyGenerate?: (params: GenerateParams) => void;
  isGenerating: boolean;

  // V2 wizard
  wizardStep: WizardStep;
  outline: OutlineItem[] | null;
  designSpec: DesignSpecData | null;
  v2Slides: V2SlideData[];
  v2Logs: string[];
  v2StatusText: string;
  downloadFilename: string | null;
  downloadUrl: string | null;

  onSessionCreate: (params: GenerateParams) => void;
  onSessionConfirm: (outline?: OutlineItem[], designSpec?: DesignSpecData) => void;
  onSessionReject: (feedback: string) => void;
  onCancel: () => void;
}

// ---------------------------------------------------------------------------
// Types & constants (same as before)
// ---------------------------------------------------------------------------

export interface GenerateParams {
  prompt: string;
  nSlides: number;
  style: string;
  imageMode: string;
  language: string;
  tone: string;
  contentProvider: string;
  contentApiKey: string;
  contentModel: string;
}

const STYLES = [
  { value: "magazine", label: "杂志风 Magazine" },
  { value: "swiss", label: "瑞士风 Swiss" },
  { value: "glassmorphism", label: "毛玻璃 Glassmorphism" },
  { value: "brutalist", label: "野兽派 Brutalist" },
];

const IMAGE_MODES = [
  { value: "ai_smart", label: "AI 审美精选", subtitle: "全管道多模态质检，配图精准有设计感（消耗 Token）" },
  { value: "gallery_direct", label: "图库关键词直出", subtitle: "直接返回图库首选，速度极快，完全免费" },
  { value: "no_image", label: "无图纯文本/几何", subtitle: "不加载网络图片，仅靠排版与色块传递信息" },
];

const TONES = [
  { value: "professional", label: "专业 Professional" },
  { value: "casual", label: "轻松 Casual" },
  { value: "educational", label: "教育 Educational" },
  { value: "sales_pitch", label: "销售 Sales Pitch" },
];

const CONTENT_PROVIDERS = [
  { value: "claude", label: "Claude (Anthropic)" },
  { value: "openai", label: "GPT-4o (OpenAI)" },
  { value: "deepseek", label: "DeepSeek" },
  { value: "qwen", label: "通义千问 (阿里)" },
  { value: "zhipu", label: "GLM-4 (智谱)" },
];

const LAYOUT_LABELS: Record<string, string> = {
  cover: "封面",
  transition: "过渡页",
  text_only: "纯文本",
  split_text_image: "图文分栏",
  multi_column_cards: "多列卡片",
  timeline: "时间线",
  comparison: "对比",
  metric_cards: "指标卡",
  swot_matrix: "SWOT 矩阵",
  free_layout: "自由排版",
  ending: "结束页",
};

// ---------------------------------------------------------------------------
// Step indicator
// ---------------------------------------------------------------------------

function StepIndicator({ step }: { step: WizardStep }) {
  const steps: { key: WizardStep; label: string }[] = [
    { key: "input", label: "输入" },
    { key: "outline_review", label: "大纲确认" },
    { key: "streaming", label: "生成中" },
    { key: "complete", label: "完成" },
  ];
  const idx = steps.findIndex((s) => s.key === step);
  return (
    <div className="flex items-center gap-1.5 mb-3 shrink-0">
      {steps.map((s, i) => (
        <div key={s.key} className="flex items-center gap-1.5">
          <div
            className={`w-5 h-5 rounded-full flex items-center justify-center text-xs font-medium border transition-colors ${
              i <= idx
                ? "bg-primary border-primary text-primary-foreground"
                : "border-border text-muted-foreground"
            }`}
          >
            {i < idx ? "✓" : i + 1}
          </div>
          <span
            className={`text-xs transition-colors ${
              i <= idx ? "text-foreground font-medium" : "text-muted-foreground"
            }`}
          >
            {s.label}
          </span>
          {i < steps.length - 1 && (
            <div
              className={`w-4 h-px transition-colors ${
                i < idx ? "bg-primary" : "bg-border"
              }`}
            />
          )}
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Color swatch
// ---------------------------------------------------------------------------

function ColorSwatches({ scheme }: { scheme: DesignSpecData["color_scheme"] }) {
  return (
    <div className="flex gap-2 items-center">
      {(["primary", "secondary", "accent"] as const).map((key) => (
        <div key={key} className="flex items-center gap-1.5">
          <div
            className="w-5 h-5 rounded border border-border"
            style={{ backgroundColor: scheme[key] }}
          />
          <span className="text-xs text-muted-foreground">
            {key === "primary" ? "60%" : key === "secondary" ? "30%" : "10%"}
          </span>
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export default function ControlPanel({
  onLegacyGenerate,
  isGenerating,
  wizardStep,
  outline,
  designSpec,
  v2Slides,
  v2Logs,
  v2StatusText,
  downloadFilename,
  downloadUrl,
  onSessionCreate,
  onSessionConfirm,
  onSessionReject,
  onCancel,
}: ControlPanelProps) {
  // ---- Step 1 form state ----
  const [prompt, setPrompt] = useState("");
  const [nSlides, setNSlides] = useState(6);
  const [style, setStyle] = useState("magazine");
  const [imageMode, setImageMode] = useState("no_image");
  const [language, setLanguage] = useState("zh-CN");
  const [tone, setTone] = useState("professional");
  const [contentProvider, setContentProvider] = useState("deepseek");
  const [contentApiKey, setContentApiKey] = useState("");
  const [contentModel, setContentModel] = useState("");

  // ---- Step 2 edit state ----
  const [editingOutline, setEditingOutline] = useState(false);
  const [outlineJson, setOutlineJson] = useState("");
  const [rejectFeedback, setRejectFeedback] = useState("");

  useEffect(() => {
    const storedProvider = getStoredProvider();
    const storedKey = getStoredApiKey(storedProvider);
    const storedModel = getStoredModel(storedProvider);
    setContentProvider(storedProvider);
    if (storedKey) setContentApiKey(storedKey);
    if (storedModel) setContentModel(storedModel);
  }, []);

  // Sync outline to JSON editor when it arrives
  useEffect(() => {
    if (outline) {
      setOutlineJson(JSON.stringify(outline, null, 2));
    }
  }, [outline]);

  // ---- Handlers ----

  const handleCreate = () => {
    onSessionCreate({
      prompt,
      nSlides,
      style,
      imageMode,
      language,
      tone,
      contentProvider,
      contentApiKey,
      contentModel,
    });
  };

  const handleConfirm = () => {
    let parsedOutline: OutlineItem[] | undefined;
    if (editingOutline && outlineJson) {
      try {
        parsedOutline = JSON.parse(outlineJson);
      } catch {
        // Use original outline if JSON is invalid
      }
    }
    onSessionConfirm(parsedOutline, designSpec ?? undefined);
  };

  const handleReject = () => {
    onSessionReject(rejectFeedback || "User rejected the outline");
    setRejectFeedback("");
  };

  const providerLabel = CONTENT_PROVIDERS.find((p) => p.value === contentProvider)?.label || contentProvider;

  // ---- Render step ----

  return (
    <div className="flex flex-col gap-3 overflow-y-auto">
      <StepIndicator step={wizardStep} />

      {/* ================================================================ */}
      {/* Step 1: Input */}
      {/* ================================================================ */}
      {(wizardStep === "input" || wizardStep === "outline_review") && (
        <>
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium">内容设置</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <label className="text-xs text-muted-foreground mb-1 block">提示词 Prompt</label>
                <Textarea
                  placeholder="输入你的 PPT 主题，例如：2025 年 AI 行业发展趋势报告"
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  rows={3}
                  className="resize-none text-sm"
                  disabled={wizardStep !== "input"}
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs text-muted-foreground mb-1 block">
                    页数: {nSlides}
                  </label>
                  <Slider
                    value={[nSlides]}
                    onValueChange={(v) => setNSlides(Array.isArray(v) ? v[0] : v)}
                    min={1}
                    max={30}
                    step={1}
                    disabled={wizardStep !== "input"}
                  />
                </div>
                <div>
                  <label className="text-xs text-muted-foreground mb-1 block">语言</label>
                  <Select value={language} onValueChange={(v) => setLanguage(v || "zh-CN")} disabled={wizardStep !== "input"}>
                    <SelectTrigger className="h-9 text-sm">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="zh-CN">中文</SelectItem>
                      <SelectItem value="en">English</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium">风格与基调</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <label className="text-xs text-muted-foreground mb-1 block">设计风格</label>
                <Select value={style} onValueChange={(v) => setStyle(v || "magazine")} disabled={wizardStep !== "input"}>
                  <SelectTrigger className="h-9 text-sm">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {STYLES.map((s) => (
                      <SelectItem key={s.value} value={s.value}>
                        {s.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs text-muted-foreground mb-1 block">语气</label>
                  <Select value={tone} onValueChange={(v) => setTone(v || "professional")} disabled={wizardStep !== "input"}>
                    <SelectTrigger className="h-9 text-sm">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {TONES.map((t) => (
                        <SelectItem key={t.value} value={t.value}>
                          {t.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <label className="text-xs text-muted-foreground mb-1 block">配图模式</label>
                  <Select value={imageMode} onValueChange={(v) => setImageMode(v || "no_image")} disabled={wizardStep !== "input"}>
                    <SelectTrigger className="h-9 text-sm">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {IMAGE_MODES.map((m) => (
                        <SelectItem key={m.value} value={m.value}>
                          <span className="font-medium">{m.label}</span>
                          <span className="block text-xs text-muted-foreground">{m.subtitle}</span>
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium">模型配置</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted-foreground">{providerLabel}{contentModel ? ` / ${contentModel}` : ""}</span>
                <span className={contentApiKey ? "text-green-400" : "text-red-400"}>
                  {contentApiKey ? "已配置" : "未配置"}
                </span>
              </div>
              <p className="text-xs text-muted-foreground/50 mt-1">
                切换到「设置」标签管理 API 密钥和测试连通性
              </p>
            </CardContent>
          </Card>
        </>
      )}

      {/* ================================================================ */}
      {/* Step 2: Outline Review (shown on top of Step 1 when outline arrives) */}
      {/* ================================================================ */}
      {wizardStep === "outline_review" && outline && (
        <Card className="border-primary/40">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium flex items-center justify-between">
              <span>大纲确认</span>
              <button
                className="text-xs text-primary hover:underline font-normal"
                onClick={() => setEditingOutline(!editingOutline)}
              >
                {editingOutline ? "可视化视图" : "编辑 JSON"}
              </button>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {/* Design spec summary */}
            {designSpec && (
              <div className="bg-muted/50 rounded-md p-3 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">风格</span>
                  <span className="font-medium">{designSpec.visual_style}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">排版趋势</span>
                  <span className="font-medium">{designSpec.typography_trend}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">配色方案 (60-30-10)</span>
                  <ColorSwatches scheme={designSpec.color_scheme} />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">受众</span>
                  <span className="font-medium">{designSpec.target_audience}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">图标库</span>
                  <span className="font-medium">{designSpec.icon_library}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">配图行为</span>
                  <span className="font-medium">{designSpec.image_behavior}</span>
                </div>
              </div>
            )}

            {/* Outline */}
            {editingOutline ? (
              <Textarea
                value={outlineJson}
                onChange={(e) => setOutlineJson(e.target.value)}
                rows={10}
                className="text-xs font-mono resize-none"
              />
            ) : (
              <div className="space-y-1.5 max-h-52 overflow-y-auto">
                {outline.map((item, i) => (
                  <div
                    key={i}
                    className="flex items-start gap-2 text-xs py-1 px-2 rounded hover:bg-muted/50 transition-colors"
                  >
                    <span className="text-muted-foreground font-mono shrink-0 mt-0.5">
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    <div className="min-w-0">
                      <span className="font-medium">{item.title}</span>
                      <span className="text-muted-foreground ml-1.5">
                        {LAYOUT_LABELS[item.layout_type] || item.layout_type}
                      </span>
                      {item.bullets && item.bullets.length > 0 && (
                        <span className="text-muted-foreground/60 ml-1.5">
                          ({item.bullets.length} bullets)
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Reject feedback */}
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">
                拒绝原因（可选，拒绝时填写）
              </label>
              <Input
                placeholder="例如：请使用更正式的语调、添加更多数据页..."
                value={rejectFeedback}
                onChange={(e) => setRejectFeedback(e.target.value)}
                className="h-8 text-xs"
              />
            </div>

            {/* Action buttons */}
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="outline"
                className="flex-1 text-xs"
                onClick={handleReject}
                disabled={isGenerating}
              >
                拒绝 · 重新生成
              </Button>
              <Button
                size="sm"
                className="flex-1 text-xs"
                onClick={handleConfirm}
                disabled={isGenerating}
              >
                确认 · 开始生成
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* ================================================================ */}
      {/* Step 1 action: Generate button */}
      {/* ================================================================ */}
      {wizardStep === "input" && (
        <Button
          size="lg"
          className="w-full font-semibold text-base shrink-0"
          onClick={handleCreate}
          disabled={isGenerating || !prompt.trim()}
        >
          {isGenerating ? (
            <span className="flex items-center gap-2">
              <span className="animate-spin h-4 w-4 border-2 border-current border-t-transparent rounded-full" />
              生成大纲中...
            </span>
          ) : (
            "开始生成"
          )}
        </Button>
      )}

      {/* ================================================================ */}
      {/* Step 3: Streaming progress */}
      {/* ================================================================ */}
      {(wizardStep === "streaming" || wizardStep === "complete") && (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">
              {wizardStep === "streaming" ? "生成进度" : "生成完成"}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {/* Progress */}
            {wizardStep === "streaming" && (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-muted-foreground">{v2StatusText || "正在生成..."}</span>
                  <span className="font-mono text-muted-foreground">
                    {v2Slides.length} 页
                  </span>
                </div>
                <div className="h-1.5 bg-muted rounded-full overflow-hidden">
                  <div
                    className="h-full bg-primary rounded-full transition-all duration-500 ease-out"
                    style={{
                      width: `${designSpec ? (v2Slides.length / designSpec.page_count) * 100 : 0}%`,
                    }}
                  />
                </div>
              </div>
            )}

            {/* Slide list */}
            {v2Slides.length > 0 && (
              <div className="space-y-1 max-h-60 overflow-y-auto">
                {v2Slides.map((s, i) => (
                  <div
                    key={i}
                    className="flex items-center gap-2 text-xs py-1 px-2 rounded hover:bg-muted/50 transition-colors"
                  >
                    <span className="text-muted-foreground font-mono shrink-0">
                      {String(s.pageIndex + 1).padStart(2, "0")}
                    </span>
                    <span className="truncate">{s.title}</span>
                    <span className="text-muted-foreground/60 shrink-0 ml-auto">
                      {LAYOUT_LABELS[s.layoutType] || s.layoutType}
                    </span>
                    {s.imageStatus && s.imageStatus !== "none" && (
                      <span
                        className={`shrink-0 w-1.5 h-1.5 rounded-full ${
                          s.imageStatus === "done" ? "bg-green-400" : "bg-yellow-400 animate-pulse"
                        }`}
                      />
                    )}
                  </div>
                ))}
              </div>
            )}

            {/* Log tail (last 6) */}
            {v2Logs.length > 0 && (
              <div className="bg-muted/30 rounded p-2 max-h-28 overflow-y-auto space-y-0.5">
                {v2Logs.slice(-6).map((log, i) => (
                  <div
                    key={i}
                    className={`text-xs font-mono ${
                      log.includes("[error]")
                        ? "text-red-400"
                        : log.includes("[warning]")
                        ? "text-yellow-400"
                        : "text-green-400/80"
                    }`}
                  >
                    {log}
                  </div>
                ))}
              </div>
            )}

            {/* Complete state */}
            {wizardStep === "complete" && (
              <div className="space-y-2">
                <div className="flex items-center gap-2 text-sm text-green-400">
                  <span className="h-2 w-2 bg-green-400 rounded-full" />
                  全部 {v2Slides.length} 页幻灯片已生成
                </div>
                {downloadFilename && downloadUrl && (
                  <Button
                    size="sm"
                    className="w-full"
                    onClick={() => {
                      const a = document.createElement("a");
                      a.href = downloadUrl;
                      a.download = downloadFilename;
                      a.click();
                    }}
                  >
                    下载 .pptx
                  </Button>
                )}
                <Button
                  size="sm"
                  variant="outline"
                  className="w-full text-xs"
                  onClick={() => {
                    onSessionReject("reset");
                  }}
                >
                  新建演示文稿
                </Button>
              </div>
            )}

            {/* Cancel during streaming */}
            {wizardStep === "streaming" && (
              <Button
                size="sm"
                variant="ghost"
                className="w-full text-xs text-muted-foreground hover:text-red-400"
                onClick={onCancel}
              >
                取消生成
              </Button>
            )}
          </CardContent>
        </Card>
      )}

    </div>
  );
}
