"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { Button } from "@/components/ui/button";
import type { SSESlideChunk, V2SlideData } from "@/hooks/useSSE";

interface PreviewCanvasProps {
  slides: SSESlideChunk[];
  currentSlideIdx: number;
  isGenerating: boolean;
  statusText: string;
  logs: string[];
  error: string | null;
  downloadFilename: string | null;
  downloadUrl: string | null;
  // V2
  v2Slides?: V2SlideData[];
  onImageClick?: (pageIndex: number, imageId: string) => void;
}

export default function PreviewCanvas({
  slides,
  currentSlideIdx,
  isGenerating,
  statusText,
  logs,
  error,
  downloadFilename,
  downloadUrl,
  v2Slides,
  onImageClick,
}: PreviewCanvasProps) {
  const svgContainerRef = useRef<HTMLDivElement>(null);
  const [viewSlideIdx, setViewSlideIdx] = useState(0);
  const [showLogs, setShowLogs] = useState(false);

  // Merge V1 + V2 slides for display
  const allSlides = v2Slides && v2Slides.length > 0
    ? v2Slides.map((s, i) => ({
        type: "slide_chunk" as const,
        slide_index: s.pageIndex,
        total_slides: s.totalPages,
        svg_content: s.svgContent,
        slide_title: s.title,
        _v2: true,
        _layoutType: s.layoutType,
        _imageStatus: s.imageStatus,
      }))
    : slides;

  // Auto-follow during generation
  useEffect(() => {
    if (isGenerating) {
      setViewSlideIdx(currentSlideIdx);
    }
  }, [currentSlideIdx, isGenerating]);

  const currentSlide = allSlides[viewSlideIdx];

  const handlePrevSlide = () => {
    if (viewSlideIdx > 0) setViewSlideIdx(viewSlideIdx - 1);
  };

  const handleNextSlide = () => {
    if (viewSlideIdx < allSlides.length - 1) setViewSlideIdx(viewSlideIdx + 1);
  };

  // Detect clicks on <image> elements inside SVG
  const handleSvgClick = useCallback(
    (e: React.MouseEvent) => {
      if (!onImageClick) return;
      const target = e.target as HTMLElement;
      if (target.tagName === "image" || target.tagName === "IMG") {
        const imageId = target.getAttribute("id") || "";
        if (imageId) {
          e.stopPropagation();
          onImageClick(viewSlideIdx, imageId);
        }
      }
    },
    [onImageClick, viewSlideIdx]
  );

  return (
    <div className="flex flex-col h-full">
      {/* Toolbar */}
      <div className="flex items-center justify-between px-4 py-2 border-b border-border bg-card/50 shrink-0">
        <div className="flex items-center gap-3">
          <span className="text-sm font-medium">
            {allSlides.length > 0
              ? `幻灯片 ${viewSlideIdx + 1} / ${allSlides.length}`
              : "预览画布"}
          </span>
          {allSlides.length > 0 && (
            <div className="flex items-center gap-1">
              <Button
                variant="outline"
                size="sm"
                onClick={handlePrevSlide}
                disabled={viewSlideIdx === 0}
              >
                ←
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={handleNextSlide}
                disabled={viewSlideIdx >= allSlides.length - 1}
              >
                →
              </Button>
            </div>
          )}
          {v2Slides && v2Slides.length > 0 && (
            <span className="text-xs text-muted-foreground">
              {v2Slides[viewSlideIdx]?.layoutType || ""}
            </span>
          )}
          {v2Slides && v2Slides.length > 0 && onImageClick && (
            <span className="text-xs text-muted-foreground/60">点击插图可复盘/替换</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          {downloadFilename && downloadUrl && (
            <Button
              size="sm"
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
            variant="ghost"
            size="sm"
            onClick={() => setShowLogs(!showLogs)}
          >
            {showLogs ? "隐藏日志" : "日志"}
          </Button>
        </div>
      </div>

      {/* Main area: SVG canvas + optional log panel */}
      <div className="flex-1 flex overflow-hidden">
        <div className="flex-1 flex items-center justify-center bg-[#1a1a2e] relative overflow-hidden">
          {error ? (
            <div className="text-red-400 text-center p-8">
              <p className="text-lg font-semibold mb-2">生成失败</p>
              <p className="text-sm opacity-80">{error}</p>
            </div>
          ) : currentSlide?.svg_content ? (
            <div
              ref={svgContainerRef}
              className="w-full h-full flex items-center justify-center p-4"
              onClick={handleSvgClick}
            >
              <div
                className="relative bg-white shadow-2xl rounded-sm overflow-hidden"
                style={{
                  width: "90%",
                  maxWidth: "1280px",
                  aspectRatio: "16 / 9",
                }}
                dangerouslySetInnerHTML={{ __html: currentSlide.svg_content }}
              />
            </div>
          ) : isGenerating ? (
            <div className="text-center text-white/70">
              <div className="animate-spin h-8 w-8 border-2 border-white/30 border-t-white rounded-full mx-auto mb-3" />
              <p className="text-sm">{statusText || "正在生成..."}</p>
            </div>
          ) : (
            <div className="text-center text-white/40">
              <svg
                className="w-16 h-16 mx-auto mb-3 opacity-30"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={1}
                  d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                />
              </svg>
              <p className="text-sm">输入提示词并点击「开始生成」</p>
              <p className="text-xs mt-1 opacity-60">SVG 实时预览将在此显示</p>
            </div>
          )}
        </div>

        {/* Log panel */}
        {showLogs && (
          <div className="w-80 border-l border-border bg-card/30 overflow-y-auto p-3 shrink-0">
            <div className="text-xs font-medium text-muted-foreground mb-2">实时日志</div>
            <div className="space-y-1 font-mono text-xs">
              {logs.length === 0 && (
                <p className="text-muted-foreground/50">等待事件...</p>
              )}
              {logs.map((log, i) => (
                <div
                  key={i}
                  className={`px-1.5 py-0.5 rounded ${
                    log.includes("[error]")
                      ? "text-red-400 bg-red-950/30"
                      : log.includes("[warning]")
                      ? "text-yellow-400 bg-yellow-950/30"
                      : "text-green-400/80"
                  }`}
                >
                  {log}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Status bar */}
      <div className="flex items-center justify-between px-4 py-1.5 border-t border-border bg-card/30 text-xs text-muted-foreground shrink-0">
        <span>
          {isGenerating ? (
            <span className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 bg-green-400 rounded-full animate-pulse" />
              {statusText || "生成中..."}
            </span>
          ) : allSlides.length > 0 ? (
            <span className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 bg-green-400 rounded-full" />
              已完成 — {allSlides.length} 页幻灯片
            </span>
          ) : (
            "就绪"
          )}
        </span>
        <span>16:9 PPT 预览</span>
      </div>
    </div>
  );
}
