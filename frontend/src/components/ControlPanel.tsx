"use client";

import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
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

interface ControlPanelProps {
  onGenerate: (params: GenerateParams) => void;
  isGenerating: boolean;
}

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

export default function ControlPanel({ onGenerate, isGenerating }: ControlPanelProps) {
  const [prompt, setPrompt] = useState("");
  const [nSlides, setNSlides] = useState(6);
  const [style, setStyle] = useState("magazine");
  const [imageMode, setImageMode] = useState("no_image");
  const [language, setLanguage] = useState("zh-CN");
  const [tone, setTone] = useState("professional");

  // Loaded from Settings tab via localStorage
  const [contentProvider, setContentProvider] = useState("deepseek");
  const [contentApiKey, setContentApiKey] = useState("");
  const [contentModel, setContentModel] = useState("");

  useEffect(() => {
    const storedProvider = getStoredProvider();
    const storedKey = getStoredApiKey(storedProvider);
    const storedModel = getStoredModel(storedProvider);
    setContentProvider(storedProvider);
    if (storedKey) setContentApiKey(storedKey);
    if (storedModel) setContentModel(storedModel);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const handleGenerate = () => {
    onGenerate({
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

  const providerLabel = CONTENT_PROVIDERS.find((p) => p.value === contentProvider)?.label || contentProvider;

  return (
    <div className="flex flex-col gap-3 overflow-y-auto">
      {/* Content */}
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
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">语言</label>
              <Select value={language} onValueChange={(v) => setLanguage(v || "zh-CN")}>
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

      {/* Style & tone */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium">风格与基调</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div>
            <label className="text-xs text-muted-foreground mb-1 block">设计风格</label>
            <Select value={style} onValueChange={(v) => setStyle(v || "magazine")}>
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
              <Select value={tone} onValueChange={(v) => setTone(v || "professional")}>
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
              <Select value={imageMode} onValueChange={(v) => setImageMode(v || "no_image")}>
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

      {/* Model status (compact) */}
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

      {/* Generate button */}
      <Button
        size="lg"
        className="w-full font-semibold text-base shrink-0"
        onClick={handleGenerate}
        disabled={isGenerating || !prompt.trim()}
      >
        {isGenerating ? (
          <span className="flex items-center gap-2">
            <span className="animate-spin h-4 w-4 border-2 border-current border-t-transparent rounded-full" />
            生成中...
          </span>
        ) : (
          "开始生成"
        )}
      </Button>
    </div>
  );
}
