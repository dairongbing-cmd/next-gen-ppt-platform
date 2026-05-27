"use client";

import { useCallback, useState } from "react";
import ControlPanel, { type GenerateParams } from "@/components/ControlPanel";
import SettingsPanel, { loadSettings } from "@/components/SettingsPanel";
import PreviewCanvas from "@/components/PreviewCanvas";
import { useSSE } from "@/hooks/useSSE";
import { streamUrl, downloadUrl } from "@/lib/api";
import { getStoredApiKey, getStoredModel } from "@/components/SettingsPanel";

export default function Home() {
  const [activeTab, setActiveTab] = useState<"generate" | "settings">("generate");

  const {
    isGenerating,
    statusText,
    logs,
    slides,
    currentSlideIdx,
    error,
    downloadFilename,
    connect,
    disconnect,
  } = useSSE();

  const handleGenerate = useCallback(
    (params: GenerateParams) => {
      const apiKey = params.contentApiKey || getStoredApiKey(params.contentProvider);
      const model = getStoredModel(params.contentProvider);
      const settings = loadSettings();

      const url = streamUrl({
        prompt: params.prompt,
        n_slides: params.nSlides,
        style: params.style,
        tone: params.tone,
        language: params.language,
        content_provider: params.contentProvider,
        content_api_key: apiKey,
        content_model: model,
        image_mode: params.imageMode,
        pexels_api_key: settings.pexelsApiKey,
        pixabay_api_key: settings.pixabayApiKey,
        vision_provider: settings.visionProvider,
        vision_api_key: settings.visionApiKey,
      });
      connect(url);
    },
    [connect]
  );

  const handleCancel = useCallback(() => {
    disconnect();
  }, [disconnect]);

  const dlUrl = downloadFilename ? downloadUrl(downloadFilename) : null;

  return (
    <div className="flex h-screen bg-background overflow-hidden">
      {/* Left panel */}
      <aside className="w-[420px] shrink-0 border-r border-border bg-card/50 flex flex-col">
        {/* Header */}
        <div className="p-4 pb-2">
          <h1 className="text-lg font-bold tracking-tight">AI PPT Platform</h1>
          <p className="text-xs text-muted-foreground">次世代 AI 幻灯片生成引擎</p>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-border px-4">
          <button
            onClick={() => setActiveTab("generate")}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              activeTab === "generate"
                ? "border-primary text-primary"
                : "border-transparent text-muted-foreground hover:text-foreground"
            }`}
          >
            生成
          </button>
          <button
            onClick={() => setActiveTab("settings")}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              activeTab === "settings"
                ? "border-primary text-primary"
                : "border-transparent text-muted-foreground hover:text-foreground"
            }`}
          >
            设置
          </button>
        </div>

        {/* Tab content */}
        <div className="flex-1 overflow-hidden p-4">
          {activeTab === "generate" ? (
            <div className="flex flex-col h-full">
              <div className="flex-1 overflow-y-auto">
                <ControlPanel
                  onGenerate={handleGenerate}
                  isGenerating={isGenerating}
                />
              </div>
              {isGenerating && (
                <button
                  onClick={handleCancel}
                  className="w-full text-xs text-muted-foreground hover:text-red-400 transition-colors py-1.5 shrink-0"
                >
                  取消生成
                </button>
              )}
            </div>
          ) : (
            <SettingsPanel />
          )}
        </div>
      </aside>

      {/* Right panel: Preview canvas */}
      <main className="flex-1 flex flex-col min-w-0">
        <PreviewCanvas
          slides={slides}
          currentSlideIdx={currentSlideIdx}
          isGenerating={isGenerating}
          statusText={statusText}
          logs={logs}
          error={error}
          downloadFilename={downloadFilename}
          downloadUrl={dlUrl}
        />
      </main>
    </div>
  );
}
