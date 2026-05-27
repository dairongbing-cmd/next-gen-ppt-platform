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
