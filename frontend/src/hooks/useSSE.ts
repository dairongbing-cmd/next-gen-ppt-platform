"use client";

import { useCallback, useRef, useState } from "react";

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

export type SSEEvent =
  | SSESlideChunk
  | SSEStatus
  | SSELog
  | SSEError
  | SSEComplete
  | SSEImageReady;

interface UseSSEOptions {
  onSlide?: (slide: SSESlideChunk) => void;
  onStatus?: (status: SSEStatus) => void;
  onLog?: (log: SSELog) => void;
  onError?: (error: SSEError) => void;
  onComplete?: (complete: SSEComplete) => void;
  onImageReady?: (image: SSEImageReady) => void;
}

export function useSSE() {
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
  const terminalRef = useRef(false); // true after complete/error received

  const disconnect = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    setIsConnected(false);
    setIsGenerating(false);
  }, []);

  const connect = useCallback(
    (url: string, callbacks?: UseSSEOptions) => {
      disconnect();
      terminalRef.current = false;
      setError(null);
      setSlides([]);
      setCurrentSlideIdx(0);
      setLogs([]);
      setDownloadFilename(null);
      setImageResult(null);

      const es = new EventSource(url);
      eventSourceRef.current = es;

      es.onopen = () => {
        setIsConnected(true);
        setIsGenerating(true);
      };

      const messageHandler = (event: MessageEvent) => {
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
          // Ignore parse errors for comment lines
        }
      };

      es.addEventListener("response", messageHandler);
      es.onerror = () => {
        setIsGenerating(false);
        // Only show generic error if we haven't already received
        // a terminal event (error/complete) — otherwise the real
        // message gets overwritten by this generic one.
        if (!terminalRef.current) {
          setError("Connection lost. The server may have stopped.");
        }
        es.close();
        setIsConnected(false);
      };

      return () => disconnect();
    },
    [disconnect]
  );

  return {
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
  };
}
