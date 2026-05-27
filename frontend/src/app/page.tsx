"use client";

import { useCallback, useState } from "react";
import ControlPanel, { type GenerateParams } from "@/components/ControlPanel";
import SettingsPanel, { loadSettings } from "@/components/SettingsPanel";
import PreviewCanvas from "@/components/PreviewCanvas";
import { ImageOverrideModal } from "@/components/ImageOverrideModal";
import { useSSE } from "@/hooks/useSSE";
import { streamUrl, downloadUrl, sessionCreate, sessionConfirm, sessionReject } from "@/lib/api";
import { getStoredApiKey, getStoredModel } from "@/components/SettingsPanel";
import type { DesignSpecData, OutlineItem } from "@/lib/api";
import type { ImageCandidate } from "@/hooks/useSSE";

export default function Home() {
  const [activeTab, setActiveTab] = useState<"generate" | "settings">("generate");

  const {
    // Legacy
    isGenerating,
    statusText,
    logs,
    slides,
    currentSlideIdx,
    error,
    downloadFilename,
    connect,
    disconnect,
    // V2
    wizardStep,
    setWizardStep,
    sessionId,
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
  } = useSSE();

  // ---- Image override modal state ----
  const [modalOpen, setModalOpen] = useState(false);
  const [modalPageIdx, setModalPageIdx] = useState(0);
  const [modalImageId, setModalImageId] = useState("");

  // ---- V2: Create session (Phase 0 + Phase 1) ----
  const handleSessionCreate = useCallback(
    async (params: GenerateParams) => {
      const apiKey = params.contentApiKey || getStoredApiKey(params.contentProvider);
      const model = params.contentModel || getStoredModel(params.contentProvider);
      const settings = loadSettings();

      try {
        setWizardStep("outline_review"); // show loading in Step 2 area
        const result = await sessionCreate({
          prompt: params.prompt,
          n_slides: params.nSlides,
          language: params.language,
          tone: params.tone,
          content_provider: params.contentProvider,
          content_api_key: apiKey,
          content_model: model,
          image_mode: params.imageMode,
          pexels_api_key: settings.pexelsApiKey,
          pixabay_api_key: settings.pixabayApiKey,
          vision_provider: settings.visionProvider,
          vision_api_key: settings.visionApiKey,
        });

        // Extract slides array from outline dict
        const slidesArray: OutlineItem[] =
          result.outline && (result.outline as any).slides
            ? (result.outline as any).slides
            : Array.isArray(result.outline)
            ? result.outline
            : [];

        setOutline(slidesArray);
        setDesignSpec(result.design_spec);
      } catch (err: any) {
        // On error, go back to input and show error
        setWizardStep("input");
        alert(err.message || "Session creation failed");
      }
    },
    [setOutline, setDesignSpec, setWizardStep]
  );

  // ---- V2: Confirm outline → start Phase 2 SSE stream ----
  const handleSessionConfirm = useCallback(
    async (updatedOutline?: OutlineItem[], updatedSpec?: DesignSpecData) => {
      if (!sessionId && !updatedSpec) {
        // No session ID yet — this shouldn't happen
        return;
      }

      const finalOutline = updatedOutline || outline || [];
      const finalSpec = updatedSpec || designSpec!;
      const sId = sessionId!;

      try {
        // First confirm the session
        await sessionConfirm(sId, finalOutline, finalSpec);

        // Then connect to the SSE stream (this sets wizardStep to "streaming")
        connectSession(sId, {});
      } catch (err: any) {
        alert(err.message || "Confirmation failed");
      }
    },
    [sessionId, outline, designSpec, connectSession]
  );

  // ---- V2: Reject outline → back to input ----
  const handleSessionReject = useCallback(
    async (feedback: string) => {
      if (sessionId) {
        try {
          await sessionReject(sessionId, feedback);
        } catch {
          // Session might already be in error state — reset locally anyway
        }
      }
      setWizardStep("input");
      setOutline(null);
      setDesignSpec(null);
    },
    [sessionId, setWizardStep, setOutline, setDesignSpec]
  );

  // ---- V2: Cancel streaming ----
  const handleCancelStreaming = useCallback(() => {
    disconnect();
    setWizardStep("complete"); // or back to input
  }, [disconnect, setWizardStep]);

  // ---- Image click → open override modal ----
  const handleImageClick = useCallback(
    (pageIndex: number, imageId: string) => {
      if (!sessionId) return;
      // Only open modal if there are image candidates for this page
      const pool = imagePools.get(pageIndex);
      if (!pool || pool.length === 0) return;
      setModalPageIdx(pageIndex);
      setModalImageId(imageId);
      setModalOpen(true);
    },
    [sessionId, imagePools]
  );

  // ---- Image replaced → update SVG in state ----
  const handleImageReplaced = useCallback(
    (pageIndex: number, updatedSvg: string) => {
      updateV2Slide(pageIndex, updatedSvg);
    },
    [updateV2Slide]
  );

  // ---- Legacy V1 generate (kept for reference, not used in V2 flow) ----
  const handleLegacyGenerate = useCallback(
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

  // ---- Download URL ----
  const dlUrl = downloadFilename ? downloadUrl(downloadFilename) : null;

  // ---- Modal data for current page ----
  const modalImagePool: ImageCandidate[] = imagePools.get(modalPageIdx) || [];
  const modalTop3: ImageCandidate[] = clipScored.get(modalPageIdx) || [];
  const modalWinner: ImageCandidate | null = visionFinalist.get(modalPageIdx) || null;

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
            <ControlPanel
              isGenerating={isGenerating}
              wizardStep={wizardStep}
              outline={outline}
              designSpec={designSpec}
              v2Slides={v2Slides}
              v2Logs={logs}
              v2StatusText={statusText}
              downloadFilename={downloadFilename}
              downloadUrl={dlUrl}
              onSessionCreate={handleSessionCreate}
              onSessionConfirm={handleSessionConfirm}
              onSessionReject={handleSessionReject}
              onCancel={handleCancelStreaming}
            />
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
          v2Slides={v2Slides}
          onImageClick={handleImageClick}
        />
      </main>

      {/* Image override modal */}
      {sessionId && (
        <ImageOverrideModal
          open={modalOpen}
          onClose={() => setModalOpen(false)}
          pageIndex={modalPageIdx}
          sessionId={sessionId}
          imagePool={modalImagePool}
          top3={modalTop3}
          winner={modalWinner}
          onReplaced={handleImageReplaced}
        />
      )}
    </div>
  );
}
