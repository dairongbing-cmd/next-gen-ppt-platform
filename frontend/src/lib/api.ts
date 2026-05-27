const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export function streamUrl(params: Record<string, string | number>): string {
  const url = new URL(`${API_BASE}/api/v1/presentations/stream`);
  Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, String(v)));
  return url.toString();
}

export function imagePipelineUrl(params: Record<string, string | number>): string {
  const url = new URL(`${API_BASE}/api/v1/presentations/image-pipeline`);
  Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, String(v)));
  return url.toString();
}

export function downloadUrl(filename: string): string {
  return `${API_BASE}/api/v1/presentations/download/${encodeURIComponent(filename)}`;
}

export interface ConnectionTestResult {
  ok: boolean;
  provider: string;
  model: string;
  provider_name: string;
  message: string;
}

export async function testConnection(
  provider: string,
  apiKey: string,
  model?: string,
): Promise<ConnectionTestResult> {
  const url = new URL(`${API_BASE}/api/v1/presentations/settings/test-connection`);
  url.searchParams.set("provider", provider);
  url.searchParams.set("api_key", apiKey);
  if (model) url.searchParams.set("model", model);
  const res = await fetch(url.toString(), { method: "POST" });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Connection test failed");
  }
  return res.json();
}

export interface ModelInfo {
  id: string;
  name: string;
}

export async function listModels(
  provider: string,
  apiKey: string,
): Promise<ModelInfo[]> {
  const url = new URL(`${API_BASE}/api/v1/presentations/settings/list-models`);
  url.searchParams.set("provider", provider);
  url.searchParams.set("api_key", apiKey);
  const res = await fetch(url.toString(), { method: "POST" });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to list models");
  }
  const data = await res.json();
  return data.models;
}

// Vision-specific settings endpoints
export function testVisionConnection(provider: string, apiKey: string): Promise<ConnectionTestResult> {
  const url = new URL(`${API_BASE}/api/v1/presentations/settings/test-vision`);
  url.searchParams.set("provider", provider);
  url.searchParams.set("api_key", apiKey);
  return fetch(url.toString(), { method: "POST" }).then(async (res) => {
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Vision connection test failed");
    }
    return res.json();
  });
}

export function listVisionModels(provider: string, apiKey: string): Promise<ModelInfo[]> {
  const url = new URL(`${API_BASE}/api/v1/presentations/settings/list-vision-models`);
  url.searchParams.set("provider", provider);
  url.searchParams.set("api_key", apiKey);
  return fetch(url.toString(), { method: "POST" }).then(async (res) => {
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Failed to list vision models");
    }
    const data = await res.json();
    return data.models;
  });
}

export function testPexelsConnection(apiKey: string): Promise<ConnectionTestResult> {
  const url = new URL(`${API_BASE}/api/v1/presentations/settings/test-pexels`);
  url.searchParams.set("api_key", apiKey);
  return fetch(url.toString(), { method: "POST" }).then(async (res) => {
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Pexels test failed");
    }
    return res.json();
  });
}

export function testPixabayConnection(apiKey: string): Promise<ConnectionTestResult> {
  const url = new URL(`${API_BASE}/api/v1/presentations/settings/test-pixabay`);
  url.searchParams.set("api_key", apiKey);
  return fetch(url.toString(), { method: "POST" }).then(async (res) => {
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Pixabay test failed");
    }
    return res.json();
  });
}

// ---------------------------------------------------------------------------
// V2 Session API (state machine driven HITL pipeline)
// ---------------------------------------------------------------------------

export interface DesignSpecData {
  canvas_ratio: string;
  page_count: number;
  target_audience: string;
  visual_style: string;
  color_scheme: { primary: string; secondary: string; accent: string };
  icon_library: string;
  typography_trend: string;
  image_behavior: string;
}

export interface OutlineItem {
  title: string;
  bullets: string[];
  layout_type: string;
  image_keyword: string;
}

export interface SessionCreateResponse {
  session_id: string;
  phase: string;
  outline: OutlineItem[];
  design_spec: DesignSpecData;
  source_summary: string;
}

export interface SessionStatusResponse {
  session_id: string;
  phase: string;
  outline: OutlineItem[] | null;
  design_spec: DesignSpecData | null;
  rendered_pages: number;
  total_pages: number;
  image_pipeline_state: Record<string, string>;
}

export async function sessionCreate(params: {
  prompt: string;
  n_slides: number;
  language?: string;
  tone?: string;
  content_provider?: string;
  content_api_key?: string;
  content_model?: string;
  image_mode?: string;
  pexels_api_key?: string;
  pixabay_api_key?: string;
  vision_provider?: string;
  vision_api_key?: string;
}): Promise<SessionCreateResponse> {
  const res = await fetch(`${API_BASE}/api/v1/presentations/session/create`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Session creation failed");
  }
  return res.json();
}

export async function sessionConfirm(
  sessionId: string,
  outline: OutlineItem[],
  designSpec: DesignSpecData
): Promise<{ session_id: string; phase: string; total_slides: number; message: string }> {
  const res = await fetch(
    `${API_BASE}/api/v1/presentations/session/${sessionId}/confirm`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId,
        outline: { slides: outline },
        design_spec: designSpec,
      }),
    }
  );
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Confirmation failed");
  }
  return res.json();
}

export async function sessionReject(
  sessionId: string,
  feedback: string
): Promise<{ session_id: string; phase: string }> {
  const res = await fetch(
    `${API_BASE}/api/v1/presentations/session/${sessionId}/reject`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ feedback }),
    }
  );
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Rejection failed");
  }
  return res.json();
}

export function sessionStreamUrl(sessionId: string): string {
  return `${API_BASE}/api/v1/presentations/session/${sessionId}/stream`;
}

export async function sessionStatus(
  sessionId: string
): Promise<SessionStatusResponse> {
  const res = await fetch(
    `${API_BASE}/api/v1/presentations/session/${sessionId}/status`
  );
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Status fetch failed");
  }
  return res.json();
}

export async function sessionDelete(
  sessionId: string
): Promise<{ session_id: string; phase: string }> {
  const res = await fetch(
    `${API_BASE}/api/v1/presentations/session/${sessionId}`,
    { method: "DELETE" }
  );
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Delete failed");
  }
  return res.json();
}

export interface ReplaceImageResponse {
  session_id: string;
  page_index: number;
  replaced: boolean;
  updated_svg: string;
  new_page_hash: string;
}

export async function replaceImage(
  sessionId: string,
  pageIndex: number,
  imageUrl: string,
  imageId?: string
): Promise<ReplaceImageResponse> {
  const res = await fetch(
    `${API_BASE}/api/v1/presentations/session/${sessionId}/slides/replace-image`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        page_index: pageIndex,
        image_url: imageUrl,
        ...(imageId ? { image_id: imageId } : {}),
      }),
    }
  );
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Image replacement failed");
  }
  return res.json();
}

// API key source URLs
export const API_KEY_URLS: Record<string, string> = {
  deepseek: "https://platform.deepseek.com/api_keys",
  claude: "https://console.anthropic.com/settings/keys",
  openai: "https://platform.openai.com/api-keys",
  qwen: "https://dashscope.console.aliyun.com/apiKey",
  zhipu: "https://open.bigmodel.cn/usercenter/apikeys",
  pexels: "https://www.pexels.com/api/",
  pixabay: "https://pixabay.com/api/docs/",
};
