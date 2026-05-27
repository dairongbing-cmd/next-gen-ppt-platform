"use client";

import { useState, useEffect, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  testConnection,
  listModels,
  testVisionConnection,
  listVisionModels,
  testPexelsConnection,
  testPixabayConnection,
  API_KEY_URLS,
} from "@/lib/api";
import type { ConnectionTestResult, ModelInfo } from "@/lib/api";

const STORAGE_KEY = "ppt_platform_settings";

const VISION_PROVIDERS = [
  { value: "claude", label: "Claude (Anthropic)", keyPlaceholder: "sk-ant-..." },
  { value: "openai", label: "GPT-4V (OpenAI)", keyPlaceholder: "sk-..." },
  { value: "qwen", label: "通义千问 VL (阿里)", keyPlaceholder: "sk-..." },
  { value: "zhipu", label: "GLM-4V (智谱)", keyPlaceholder: "sk-..." },
  { value: "deepseek", label: "DeepSeek", keyPlaceholder: "sk-..." },
];

const CONTENT_PROVIDERS = [
  { value: "deepseek", label: "DeepSeek", keyPlaceholder: "sk-...", defaultModel: "deepseek-chat" },
  { value: "claude", label: "Claude (Anthropic)", keyPlaceholder: "sk-ant-...", defaultModel: "claude-sonnet-4-6" },
  { value: "openai", label: "GPT-4o (OpenAI)", keyPlaceholder: "sk-...", defaultModel: "gpt-4o" },
  { value: "qwen", label: "通义千问 (阿里)", keyPlaceholder: "sk-...", defaultModel: "qwen-max" },
  { value: "zhipu", label: "GLM-4 (智谱)", keyPlaceholder: "sk-...", defaultModel: "glm-4" },
];

export interface AppSettings {
  provider: string;
  apiKey: string;
  model: string;
  visionProvider: string;
  visionApiKey: string;
  visionModel: string;
  pexelsApiKey: string;
  pixabayApiKey: string;
}

function defaultSettings(): AppSettings {
  return {
    provider: "deepseek", apiKey: "", model: "",
    visionProvider: "claude", visionApiKey: "", visionModel: "",
    pexelsApiKey: "", pixabayApiKey: "",
  };
}

export function loadSettings(): AppSettings {
  if (typeof window === "undefined") return defaultSettings();
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return { ...defaultSettings(), ...JSON.parse(raw) };
  } catch { /* corrupted */ }
  return defaultSettings();
}

export function saveSettings(s: AppSettings) {
  if (typeof window === "undefined") return;
  localStorage.setItem(STORAGE_KEY, JSON.stringify(s));
}

export function getStoredApiKey(provider: string): string {
  const s = loadSettings();
  return s.provider === provider ? s.apiKey : "";
}

export function getStoredModel(provider: string): string {
  const s = loadSettings();
  return s.provider === provider ? s.model : "";
}

export function getStoredProvider(): string {
  const s = loadSettings();
  return s.provider || "deepseek";
}

// ---- Shared UI: API Key input row with link and test button ---- //

function ApiKeyRow({
  label,
  value,
  onChange,
  placeholder,
  providerKey,
  isTesting,
  testStatus,
  testError,
  onTest,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
  providerKey: string;
  isTesting: boolean;
  testStatus: ConnectionTestResult | null;
  testError: string | null;
  onTest: () => void;
}) {
  const keyUrl = API_KEY_URLS[providerKey];
  return (
    <div>
      <label className="text-xs text-muted-foreground mb-1 block">{label}</label>
      <Input
        type="password"
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 text-sm"
      />
      <div className="flex items-center gap-2 mt-1.5">
        {keyUrl && (
          <a
            href={keyUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-primary/70 hover:text-primary underline transition-colors shrink-0"
          >
            获取 Key →
          </a>
        )}
        <Button
          variant="outline"
          size="sm"
          className="text-xs h-7"
          onClick={onTest}
          disabled={isTesting || !value.trim()}
        >
          {isTesting ? "测试中..." : "测试连接"}
        </Button>
        {testStatus && (
          <span className="text-xs text-green-400 truncate">{testStatus.message}</span>
        )}
        {testError && (
          <span className="text-xs text-red-400 truncate">{testError}</span>
        )}
      </div>
    </div>
  );
}

// ---- Settings Panel ---- //

export default function SettingsPanel() {
  // Content LLM
  const [provider, setProvider] = useState("deepseek");
  const [apiKey, setApiKey] = useState("");
  const [model, setModel] = useState("");
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [useManualModel, setUseManualModel] = useState(false);

  // Content test state
  const [isTesting, setIsTesting] = useState(false);
  const [connStatus, setConnStatus] = useState<ConnectionTestResult | null>(null);
  const [connError, setConnError] = useState<string | null>(null);
  const [isFetchingModels, setIsFetchingModels] = useState(false);
  const [modelFetchError, setModelFetchError] = useState<string | null>(null);

  // Vision
  const [visionProvider, setVisionProvider] = useState("claude");
  const [visionApiKey, setVisionApiKey] = useState("");
  const [visionModel, setVisionModel] = useState("");
  const [visionModels, setVisionModels] = useState<ModelInfo[]>([]);
  const [useManualVisionModel, setUseManualVisionModel] = useState(false);

  const [isTestingVision, setIsTestingVision] = useState(false);
  const [visionConnStatus, setVisionConnStatus] = useState<ConnectionTestResult | null>(null);
  const [visionConnError, setVisionConnError] = useState<string | null>(null);
  const [isFetchingVisionModels, setIsFetchingVisionModels] = useState(false);
  const [visionModelFetchError, setVisionModelFetchError] = useState<string | null>(null);

  // Pexels
  const [pexelsApiKey, setPexelsApiKey] = useState("");
  const [isTestingPexels, setIsTestingPexels] = useState(false);
  const [pexelsStatus, setPexelsStatus] = useState<ConnectionTestResult | null>(null);
  const [pexelsError, setPexelsError] = useState<string | null>(null);

  // Pixabay
  const [pixabayApiKey, setPixabayApiKey] = useState("");
  const [isTestingPixabay, setIsTestingPixabay] = useState(false);
  const [pixabayStatus, setPixabayStatus] = useState<ConnectionTestResult | null>(null);
  const [pixabayError, setPixabayError] = useState<string | null>(null);

  const [saved, setSaved] = useState(false);

  // Load from localStorage on mount
  useEffect(() => {
    const s = loadSettings();
    setProvider(s.provider || "deepseek");
    setApiKey(s.apiKey || "");
    setModel(s.model || "");
    setVisionProvider(s.visionProvider || "claude");
    setVisionApiKey(s.visionApiKey || "");
    setVisionModel(s.visionModel || "");
    setPexelsApiKey(s.pexelsApiKey || "");
    setPixabayApiKey(s.pixabayApiKey || "");
  }, []);

  const handleProviderChange = (p: string) => {
    setProvider(p);
    setConnStatus(null); setConnError(null);
    setModelFetchError(null); setModels([]);
    setUseManualModel(false);
    const cfg = CONTENT_PROVIDERS.find((x) => x.value === p);
    setModel(cfg?.defaultModel || "");
  };

  // ---- Content LLM handlers ---- //
  const handleTestConnection = useCallback(async () => {
    setIsTesting(true); setConnStatus(null); setConnError(null);
    try {
      const result = await testConnection(provider, apiKey, model || undefined);
      setConnStatus(result);
    } catch (err: any) {
      setConnError(err.message || "Test failed");
    } finally {
      setIsTesting(false);
    }
  }, [provider, apiKey, model]);

  const handleFetchModels = useCallback(async () => {
    setIsFetchingModels(true); setModelFetchError(null); setModels([]);
    try {
      const list = await listModels(provider, apiKey);
      setModels(list); setUseManualModel(false);
      if (list.length === 0) setModelFetchError("No models returned");
    } catch (err: any) {
      setModelFetchError(err.message || "Failed to fetch");
    } finally {
      setIsFetchingModels(false);
    }
  }, [provider, apiKey]);

  // ---- Vision handlers ---- //
  const handleTestVision = useCallback(async () => {
    setIsTestingVision(true); setVisionConnStatus(null); setVisionConnError(null);
    try {
      const result = await testVisionConnection(visionProvider, visionApiKey);
      setVisionConnStatus(result);
    } catch (err: any) {
      setVisionConnError(err.message || "Test failed");
    } finally {
      setIsTestingVision(false);
    }
  }, [visionProvider, visionApiKey]);

  const handleFetchVisionModels = useCallback(async () => {
    setIsFetchingVisionModels(true); setVisionModelFetchError(null); setVisionModels([]);
    try {
      const list = await listVisionModels(visionProvider, visionApiKey);
      setVisionModels(list); setUseManualVisionModel(false);
      if (list.length === 0) setVisionModelFetchError("No models returned");
    } catch (err: any) {
      setVisionModelFetchError(err.message || "Failed to fetch");
    } finally {
      setIsFetchingVisionModels(false);
    }
  }, [visionProvider, visionApiKey]);

  // ---- Pexels / Pixabay handlers ---- //
  const handleTestPexels = useCallback(async () => {
    setIsTestingPexels(true); setPexelsStatus(null); setPexelsError(null);
    try {
      const result = await testPexelsConnection(pexelsApiKey);
      setPexelsStatus(result);
    } catch (err: any) {
      setPexelsError(err.message || "Test failed");
    } finally {
      setIsTestingPexels(false);
    }
  }, [pexelsApiKey]);

  const handleTestPixabay = useCallback(async () => {
    setIsTestingPixabay(true); setPixabayStatus(null); setPixabayError(null);
    try {
      const result = await testPixabayConnection(pixabayApiKey);
      setPixabayStatus(result);
    } catch (err: any) {
      setPixabayError(err.message || "Test failed");
    } finally {
      setIsTestingPixabay(false);
    }
  }, [pixabayApiKey]);

  const handleSave = () => {
    saveSettings({
      provider, apiKey, model,
      visionProvider, visionApiKey, visionModel,
      pexelsApiKey, pixabayApiKey,
    });
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  const providerCfg = CONTENT_PROVIDERS.find((x) => x.value === provider);
  const visionCfg = VISION_PROVIDERS.find((x) => x.value === visionProvider);

  return (
    <div className="flex flex-col gap-4 overflow-y-auto max-h-full pr-2">
      {/* Content LLM Provider */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium">内容生成模型</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="grid grid-cols-2 gap-2">
            {CONTENT_PROVIDERS.map((p) => (
              <button
                key={p.value}
                onClick={() => handleProviderChange(p.value)}
                className={`text-left px-3 py-2 rounded-md border text-xs transition-colors ${
                  provider === p.value
                    ? "border-primary bg-primary/10 text-primary"
                    : "border-border hover:border-primary/40 text-muted-foreground"
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>

          <ApiKeyRow
            label="API Key"
            value={apiKey}
            onChange={(v) => { setApiKey(v); setConnStatus(null); setConnError(null); }}
            placeholder={providerCfg?.keyPlaceholder || "sk-..."}
            providerKey={provider}
            isTesting={isTesting}
            testStatus={connStatus}
            testError={connError}
            onTest={handleTestConnection}
          />

          <div>
            <label className="text-xs text-muted-foreground mb-1 block">模型</label>
            {models.length > 0 && !useManualModel ? (
              <Select value={model} onValueChange={(v) => setModel(v || "")}>
                <SelectTrigger className="h-9 text-sm"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {models.map((m) => (
                    <SelectItem key={m.id} value={m.id}>{m.name}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            ) : (
              <Input
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder={providerCfg?.defaultModel || "model name"}
                className="h-9 text-sm"
              />
            )}
            <div className="flex items-center gap-2 mt-1.5">
              <Button
                variant="outline" size="sm" className="text-xs h-7"
                onClick={handleFetchModels}
                disabled={isFetchingModels || !apiKey.trim()}
              >
                {isFetchingModels ? "获取中..." : "获取模型列表"}
              </Button>
              {models.length > 0 && (
                <button
                  className="text-xs text-muted-foreground hover:text-foreground"
                  onClick={() => setUseManualModel(!useManualModel)}
                >
                  {useManualModel ? "使用列表" : "手动输入"}
                </button>
              )}
            </div>
            {modelFetchError && <p className="text-xs text-red-400 mt-1">{modelFetchError}</p>}
          </div>
        </CardContent>
      </Card>

      {/* Vision LLM */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium">配图视觉模型</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div>
            <label className="text-xs text-muted-foreground mb-1 block">模型</label>
            <Select value={visionProvider} onValueChange={(v) => { setVisionProvider(v || "claude"); setVisionConnStatus(null); setVisionConnError(null); setVisionModels([]); }}>
              <SelectTrigger className="h-9 text-sm"><SelectValue /></SelectTrigger>
              <SelectContent>
                {VISION_PROVIDERS.map((p) => (
                  <SelectItem key={p.value} value={p.value}>{p.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <ApiKeyRow
            label="Vision API Key"
            value={visionApiKey}
            onChange={(v) => { setVisionApiKey(v); setVisionConnStatus(null); setVisionConnError(null); }}
            placeholder={visionCfg?.keyPlaceholder || "sk-..."}
            providerKey={visionProvider}
            isTesting={isTestingVision}
            testStatus={visionConnStatus}
            testError={visionConnError}
            onTest={handleTestVision}
          />

          <div>
            <label className="text-xs text-muted-foreground mb-1 block">Vision 模型名</label>
            {visionModels.length > 0 && !useManualVisionModel ? (
              <Select value={visionModel} onValueChange={(v) => setVisionModel(v || "")}>
                <SelectTrigger className="h-9 text-sm"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {visionModels.map((m) => (
                    <SelectItem key={m.id} value={m.id}>{m.name}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            ) : (
              <Input
                value={visionModel}
                onChange={(e) => setVisionModel(e.target.value)}
                placeholder="model name (auto-filled if empty)"
                className="h-9 text-sm"
              />
            )}
            <div className="flex items-center gap-2 mt-1.5">
              <Button
                variant="outline" size="sm" className="text-xs h-7"
                onClick={handleFetchVisionModels}
                disabled={isFetchingVisionModels || !visionApiKey.trim()}
              >
                {isFetchingVisionModels ? "获取中..." : "获取模型列表"}
              </Button>
              {visionModels.length > 0 && (
                <button
                  className="text-xs text-muted-foreground hover:text-foreground"
                  onClick={() => setUseManualVisionModel(!useManualVisionModel)}
                >
                  {useManualVisionModel ? "使用列表" : "手动输入"}
                </button>
              )}
            </div>
            {visionModelFetchError && <p className="text-xs text-red-400 mt-1">{visionModelFetchError}</p>}
          </div>
        </CardContent>
      </Card>

      {/* Pexels */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium">Pexels 图库</CardTitle>
        </CardHeader>
        <CardContent>
          <ApiKeyRow
            label="Pexels API Key"
            value={pexelsApiKey}
            onChange={(v) => { setPexelsApiKey(v); setPexelsStatus(null); setPexelsError(null); }}
            placeholder="Pexels key..."
            providerKey="pexels"
            isTesting={isTestingPexels}
            testStatus={pexelsStatus}
            testError={pexelsError}
            onTest={handleTestPexels}
          />
        </CardContent>
      </Card>

      {/* Pixabay */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium">Pixabay 图库</CardTitle>
        </CardHeader>
        <CardContent>
          <ApiKeyRow
            label="Pixabay API Key"
            value={pixabayApiKey}
            onChange={(v) => { setPixabayApiKey(v); setPixabayStatus(null); setPixabayError(null); }}
            placeholder="Pixabay key..."
            providerKey="pixabay"
            isTesting={isTestingPixabay}
            testStatus={pixabayStatus}
            testError={pixabayError}
            onTest={handleTestPixabay}
          />
        </CardContent>
      </Card>

      {/* Save */}
      <Card>
        <CardContent className="pt-4 space-y-3">
          <Button size="sm" className="w-full text-sm" onClick={handleSave}>
            {saved ? "已保存" : "保存所有配置"}
          </Button>
          <p className="text-xs text-muted-foreground text-center">
            配置保存在浏览器 localStorage 中
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
