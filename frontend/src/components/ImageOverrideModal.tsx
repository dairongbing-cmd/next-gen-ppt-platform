"use client";

import { memo, useCallback, useState } from "react";
import { Button } from "@/components/ui/button";
import { replaceImage } from "@/lib/api";
import type { ImageCandidate } from "@/hooks/useSSE";

interface ImageOverrideModalProps {
  open: boolean;
  onClose: () => void;
  pageIndex: number;
  sessionId: string;
  imagePool: ImageCandidate[];
  top3: ImageCandidate[];
  winner: ImageCandidate | null;
  onReplaced: (pageIndex: number, updatedSvg: string) => void;
}

export const ImageOverrideModal = memo(function ImageOverrideModal({
  open,
  onClose,
  pageIndex,
  sessionId,
  imagePool,
  top3,
  winner,
  onReplaced,
}: ImageOverrideModalProps) {
  const [replacingIdx, setReplacingIdx] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const candidates = imagePool.length > 0 ? imagePool : [];

  const handleReplace = useCallback(
    async (candidate: ImageCandidate, idx: number) => {
      if (!candidate.url) return;
      setReplacingIdx(idx);
      setError(null);
      try {
        const result = await replaceImage(
          sessionId,
          pageIndex,
          candidate.url
        );
        onReplaced(pageIndex, result.updated_svg);
        onClose();
      } catch (err: any) {
        setError(err.message || "Replacement failed");
      } finally {
        setReplacingIdx(null);
      }
    },
    [sessionId, pageIndex, onReplaced, onClose]
  );

  if (!open) return null;

  const winnerUrl = winner?.url || "";
  const top3Urls = new Set(top3.map((c) => c.url));

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="bg-card border border-border rounded-xl shadow-2xl w-[720px] max-h-[85vh] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3 border-b border-border shrink-0">
          <div>
            <h2 className="text-sm font-semibold">
              第 {pageIndex + 1} 页 — 配图复盘与手动平替
            </h2>
            <p className="text-xs text-muted-foreground mt-0.5">
              共 {candidates.length} 张候选图 · 点击任意图片即可替换当前插图
            </p>
          </div>
          <Button variant="ghost" size="sm" className="text-xs" onClick={onClose}>
            关闭
          </Button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-4">
          {error && (
            <div className="bg-red-950/30 border border-red-800/50 rounded-md px-3 py-2 text-xs text-red-400 mb-3">
              {error}
            </div>
          )}

          {candidates.length === 0 ? (
            <div className="text-center text-muted-foreground py-12">
              <p className="text-sm">该页没有候选配图</p>
              <p className="text-xs mt-1 opacity-60">
                可能是配图模式设置为「无图」或图库未返回结果
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-5 gap-3">
              {candidates.map((c, i) => {
                const isWinner = c.url === winnerUrl;
                const isTop3 = top3Urls.has(c.url);
                const isReplacing = replacingIdx === i;
                const thumbUrl = c.thumb_url || c.url;

                return (
                  <button
                    key={i}
                    disabled={isReplacing}
                    onClick={() => handleReplace(c, i)}
                    className={`relative group rounded-lg overflow-hidden border-2 transition-all hover:scale-[1.03] active:scale-95 disabled:opacity-50 disabled:cursor-wait ${
                      isWinner
                        ? "border-green-400 shadow-lg shadow-green-400/20"
                        : isTop3
                        ? "border-yellow-400/60"
                        : "border-transparent hover:border-primary/60"
                    }`}
                  >
                    {/* Thumbnail */}
                    <div className="aspect-[4/3] bg-muted relative overflow-hidden">
                      <img
                        src={thumbUrl}
                        alt={c.title || `候选 ${i + 1}`}
                        className="w-full h-full object-cover"
                        loading="lazy"
                        onError={(e) => {
                          (e.target as HTMLImageElement).style.display = "none";
                        }}
                      />
                      {/* Score badge */}
                      {(c.clip_score ?? c.vision_score) != null && (
                        <div className="absolute top-1 left-1 bg-black/70 text-white text-[10px] px-1.5 py-0.5 rounded font-mono">
                          {c.vision_score != null
                            ? `V:${(c.vision_score * 100).toFixed(0)}`
                            : `CLIP:${((c.clip_score ?? 0) * 100).toFixed(0)}`}
                        </div>
                      )}
                      {/* Winner badge */}
                      {isWinner && (
                        <div className="absolute top-1 right-1 bg-green-500 text-white text-[10px] px-1.5 py-0.5 rounded font-medium">
                          当前
                        </div>
                      )}
                      {/* Hover overlay */}
                      <div className="absolute inset-0 bg-primary/40 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                        <span className="text-white text-xs font-medium">替换</span>
                      </div>
                      {/* Replacing spinner */}
                      {isReplacing && (
                        <div className="absolute inset-0 bg-black/60 flex items-center justify-center">
                          <span className="animate-spin h-5 w-5 border-2 border-white/30 border-t-white rounded-full" />
                        </div>
                      )}
                    </div>
                    {/* Info */}
                    <div className="p-1.5 text-left bg-card">
                      <p className="text-[10px] leading-tight truncate text-muted-foreground">
                        {c.title || c.author || `#${i + 1}`}
                      </p>
                      {c.provider && (
                        <p className="text-[9px] text-muted-foreground/50">{c.provider}</p>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-5 py-2.5 border-t border-border shrink-0 flex items-center gap-2 text-xs text-muted-foreground">
          <span className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-green-400" /> 当前胜出
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-yellow-400/60" /> CLIP 前3
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full border border-border" /> 其余候选
          </span>
        </div>
      </div>
    </div>
  );
});
