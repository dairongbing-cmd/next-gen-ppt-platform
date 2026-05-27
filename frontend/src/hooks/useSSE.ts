"use client";

import { useCallback, useRef, useState } from "react";
import type { DesignSpecData, OutlineItem } from "@/lib/api";

// ---------------------------------------------------------------------------
// Legacy (V1) event types — kept for backward compatibility
// ---------------------------------------------------------------------------

export interface SSESlideChunk {
  type: "slide_chunk";
  slide_index: number;
  total_slides: number;
  svg_content: string | null;
  slide_title: string | null;
}

export interface SSEStatus {
  type: "status";
  status: string;
}

export interface SSELog {
  type: "log";
  message: string;
  level: string;
}

export interface SSEError {
  type: "error";
  detail: string;
}

export interface SSEComplete {
  type: "complete";
  pptx_url: string | null;
  slide_count: number;
}

export interface SSEImageReady {
  type: "image_ready";
  keyword: string;
  provider: string;
  title: string;
  author: string;
  source_url: string;
  download_url: string;
  clip_score: number;
  base64_svg_embed: string;
  css_overlay: string;
  width: number;
  height: number;
}

// ---------------------------------------------------------------------------
// V2 event types — state machine driven HITL pipeline
// ---------------------------------------------------------------------------

export interface SSEOutlineReady {
  type: "outline_ready";
  session_id: string;
  outline: OutlineItem[];
  design_spec: DesignSpecData;
  total_slides: number;
}

export interface SSEAwaitingConfirmation {
  type: "awaiting_confirmation";
  session_id: string;
  message: string;
}

export interface SSESlidePageComplete {
  type: "slide_page_complete";
  session_id: string;
  page_index: number;
  total_pages: number;
  slide_title: string;
  svg_content: string;
  layout_type: string;
  image_status: string;
}

export interface ImageCandidate {
  url: string;
  thumb_url?: string;
  title?: string;
  author?: string;
  source_url?: string;
  clip_score?: number;
  vision_score?: number;
  vision_reason?: string;
  provider?: string;
  width?: number;
  height?: number;
}

export interface SSEImagePoolFetched {
  type: "image_pool_fetched";
  session_id: string;
  page_index: number;
  candidates: ImageCandidate[];
  total_found: number;
}

export interface SSEClipScored {
  type: "clip_scored";
  session_id: string;
  page_index: number;
  top3: ImageCandidate[];
}

export interface SSEVisionFinalist {
  type: "vision_finalist";
  session_id: string;
  page_index: number;
  winner: ImageCandidate;
  runner_up_urls: string[];
}

export type SSEEvent =
  | SSESlideChunk
  | SSEStatus
  | SSELog
  | SSEError
  | SSEComplete
  | SSEImageReady
  | SSEOutlineReady
  | SSEAwaitingConfirmation
  | SSESlidePageComplete
  | SSEImagePoolFetched
  | SSEClipScored
  | SSEVisionFinalist;

// ---------------------------------------------------------------------------
// Hooks
// ---------------------------------------------------------------------------

export type WizardStep = "input" | "outline_review" | "streaming" | "complete";

export interface V2SlideData {
  pageIndex: number;
  totalPages: number;
  title: string;
  svgContent: string;
  layoutType: string;
  imageStatus: string;
}

interface UseSSEOptions {
  onSlide?: (slide: SSESlideChunk) => void;
  onStatus?: (status: SSEStatus) => void;
  onLog?: (log: SSELog) => void;
  onError?: (error: SSEError) => void;
  onComplete?: (complete: SSEComplete) => void;
  onImageReady?: (image: SSEImageReady) => void;
}

export function useSSE() {
  // ---- Legacy state ----
  const [isConnected, setIsConnected] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [statusText, setStatusText] = useState("");
  const [logs, setLogs] = useState<string[]>([]);
  const [slides, setSlides] = useState<SSESlideChunk[]>([]);
  const [currentSlideIdx, setCurrentSlideIdx] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [downloadFilename, setDownloadFilename] = useState<string | null>(null);
  const [imageResult, setImageResult] = useState<SSEImageReady | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);
  const terminalRef = useRef(false);

  // ---- V2 multi-phase state ----
  const [wizardStep, setWizardStep] = useState<WizardStep>("input");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [outline, setOutline] = useState<OutlineItem[] | null>(null);
  const [designSpec, setDesignSpec] = useState<DesignSpecData | null>(null);
  const [v2Slides, setV2Slides] = useState<V2SlideData[]>([]);
  const [imagePools, setImagePools] = useState<Map<number, ImageCandidate[]>>(new Map());
  const [clipScored, setClipScored] = useState<Map<number, ImageCandidate[]>>(new Map());
  const [visionFinalist, setVisionFinalist] = useState<Map<number, ImageCandidate>>(new Map());

  const disconnect = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    setIsConnected(false);
    setIsGenerating(false);
  }, []);

  // ---- Common reset ----
  const resetState = useCallback(() => {
    terminalRef.current = false;
    setError(null);
    setSlides([]);
    setCurrentSlideIdx(0);
    setLogs([]);
    setDownloadFilename(null);
    setImageResult(null);
    // V2 reset
    setWizardStep("input");
    setSessionId(null);
    setOutline(null);
    setDesignSpec(null);
    setV2Slides([]);
    setImagePools(new Map());
    setClipScored(new Map());
    setVisionFinalist(new Map());
  }, []);

  // ---- Legacy V1 connect ----
  const connect = useCallback(
    (url: string, callbacks?: UseSSEOptions) => {
      disconnect();
      resetState();

      const es = new EventSource(url);
      eventSourceRef.current = es;

      es.onopen = () => {
        setIsConnected(true);
        setIsGenerating(true);
      };

      const handler = (event: MessageEvent) => {
        try {
          const data: SSEEvent = JSON.parse(event.data);
          switch (data.type) {
            case "status":
              setStatusText(data.status);
              callbacks?.onStatus?.(data);
              break;
            case "slide_chunk":
              setSlides((prev) => [...prev, data]);
              setCurrentSlideIdx(data.slide_index - 1);
              callbacks?.onSlide?.(data);
              break;
            case "log":
              setLogs((prev) => [...prev, `[${data.level}] ${data.message}`]);
              callbacks?.onLog?.(data);
              break;
            case "error":
              terminalRef.current = true;
              setError(data.detail);
              setIsGenerating(false);
              callbacks?.onError?.(data);
              break;
            case "complete":
              terminalRef.current = true;
              setIsGenerating(false);
              if (data.pptx_url) {
                const parts = data.pptx_url.split("/");
                setDownloadFilename(parts[parts.length - 1]);
              }
              callbacks?.onComplete?.(data);
              break;
            case "image_ready":
              setImageResult(data);
              setIsGenerating(false);
              callbacks?.onImageReady?.(data);
              break;
          }
        } catch {
          // Ignore parse errors
        }
      };

      es.addEventListener("response", handler);
      es.onerror = () => {
        setIsGenerating(false);
        if (!terminalRef.current) {
          setError("Connection lost. The server may have stopped.");
        }
        es.close();
        setIsConnected(false);
      };

      return () => disconnect();
    },
    [disconnect, resetState]
  );

  // ---- V2 session connect ----
  const connectSession = useCallback(
    (sId: string, callbacks?: {
      onOutlineReady?: (data: SSEOutlineReady) => void;
      onAwaitingConfirmation?: (data: SSEAwaitingConfirmation) => void;
      onSlidePage?: (data: SSESlidePageComplete) => void;
      onImagePoolFetched?: (data: SSEImagePoolFetched) => void;
      onClipScored?: (data: SSEClipScored) => void;
      onVisionFinalist?: (data: SSEVisionFinalist) => void;
      onLog?: (log: SSELog) => void;
      onError?: (error: SSEError) => void;
      onComplete?: (complete: SSEComplete) => void;
      onStatus?: (status: SSEStatus) => void;
    }) => {
      disconnect();
      resetState();
      setSessionId(sId);

      const url = `${process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000"}/api/v1/presentations/session/${sId}/stream`;
      const es = new EventSource(url);
      eventSourceRef.current = es;

      es.onopen = () => {
        setIsConnected(true);
        setIsGenerating(true);
        setWizardStep("streaming");
      };

      const handler = (event: MessageEvent) => {
        try {
          const data: SSEEvent = JSON.parse(event.data);

          switch (data.type) {
            // ---- V2 events ----
            case "outline_ready":
              setOutline(data.outline);
              setDesignSpec(data.design_spec as DesignSpecData);
              setSessionId(data.session_id);
              setWizardStep("outline_review");
              setIsGenerating(false);
              callbacks?.onOutlineReady?.(data);
              break;

            case "awaiting_confirmation":
              setWizardStep("outline_review");
              setIsGenerating(false);
              setStatusText(data.message);
              callbacks?.onAwaitingConfirmation?.(data);
              break;

            case "slide_page_complete":
              setV2Slides((prev) => [
                ...prev,
                {
                  pageIndex: data.page_index,
                  totalPages: data.total_pages,
                  title: data.slide_title,
                  svgContent: data.svg_content,
                  layoutType: data.layout_type,
                  imageStatus: data.image_status,
                },
              ]);
              setCurrentSlideIdx(data.page_index);
              setStatusText(`Page ${data.page_index + 1}/${data.total_pages}: ${data.slide_title}`);
              callbacks?.onSlidePage?.(data);
              break;

            case "image_pool_fetched":
              setImagePools((prev) => {
                const next = new Map(prev);
                next.set(data.page_index, data.candidates);
                return next;
              });
              setLogs((prev) => [
                ...prev,
                `[info] Page ${data.page_index + 1}: ${data.total_found} images fetched`,
              ]);
              callbacks?.onImagePoolFetched?.(data);
              break;

            case "clip_scored":
              setClipScored((prev) => {
                const next = new Map(prev);
                next.set(data.page_index, data.top3);
                return next;
              });
              setLogs((prev) => [
                ...prev,
                `[info] Page ${data.page_index + 1}: CLIP top 3 scored`,
              ]);
              callbacks?.onClipScored?.(data);
              break;

            case "vision_finalist":
              setVisionFinalist((prev) => {
                const next = new Map(prev);
                next.set(data.page_index, data.winner);
                return next;
              });
              setLogs((prev) => [
                ...prev,
                `[info] Page ${data.page_index + 1}: Vision finalist selected`,
              ]);
              callbacks?.onVisionFinalist?.(data);
              break;

            // ---- Legacy events (also used in V2 stream) ----
            case "status":
              setStatusText(data.status);
              callbacks?.onStatus?.(data);
              break;

            case "log":
              setLogs((prev) => [...prev, `[${data.level}] ${data.message}`]);
              callbacks?.onLog?.(data);
              break;

            case "error":
              terminalRef.current = true;
              setError(data.detail);
              setIsGenerating(false);
              setWizardStep("input");
              callbacks?.onError?.(data);
              break;

            case "complete":
              terminalRef.current = true;
              setIsGenerating(false);
              setWizardStep("complete");
              if (data.pptx_url) {
                const parts = data.pptx_url.split("/");
                setDownloadFilename(parts[parts.length - 1]);
              }
              callbacks?.onComplete?.(data);
              break;

            // Legacy slide_chunk — treat as slide_page_complete for V2 sessions
            case "slide_chunk":
              setSlides((prev) => [...prev, data]);
              setCurrentSlideIdx(data.slide_index - 1);
              break;

            case "image_ready":
              setImageResult(data);
              break;
          }
        } catch {
          // Ignore parse errors
        }
      };

      es.addEventListener("response", handler);
      es.onerror = () => {
        setIsGenerating(false);
        if (!terminalRef.current) {
          setError("Connection lost. The server may have stopped.");
        }
        es.close();
        setIsConnected(false);
      };

      return () => disconnect();
    },
    [disconnect, resetState]
  );

  // ---- Update slide in v2Slides (for image replacement) ----
  const updateV2Slide = useCallback(
    (pageIndex: number, svgContent: string) => {
      setV2Slides((prev) =>
        prev.map((s) =>
          s.pageIndex === pageIndex ? { ...s, svgContent } : s
        )
      );
    },
    []
  );

  return {
    // Legacy
    isConnected,
    isGenerating,
    statusText,
    logs,
    slides,
    currentSlideIdx,
    error,
    downloadFilename,
    imageResult,
    connect,
    disconnect,
    // V2
    wizardStep,
    setWizardStep,
    sessionId,
    setSessionId,
    outline,
    setOutline,
    designSpec,
    setDesignSpec,
    v2Slides,
    imagePools,
    clipScored,
    visionFinalist,
    connectSession,
    updateV2Slide,
  };
}
