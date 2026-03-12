import React, { useState, useEffect, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { i18n as i18nInstance, locale } from "@/lib/i18n.js";
import { GlobeIcon, CheckIcon, Cross2Icon, ReloadIcon, CopyIcon, LockClosedIcon, LockOpen1Icon, EyeOpenIcon, EyeClosedIcon } from '@radix-ui/react-icons';

import {
    Card,
    CardContent,
    CardDescription,
    CardHeader,
    CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import {
    Alert,
    AlertDescription,
    AlertTitle,
} from "@/components/ui/alert";

export default function HttpServerSettings() {
    const { t } = useTranslation(locale.get(), { i18n: i18nInstance });
    
    const [serverStatus, setServerStatus] = useState({
        running: false,
        port: 3000,
        modelPath: null,
        modelName: null,
        corsOrigin: '*',
        threads: 4,
        ctxSize: 2048,
        nGpuLayers: 0,
        apiKeyEnabled: false,
        apiKey: null
    });
    
    const [port, setPort] = useState(3000);
    const [nGpuLayers, setNGpuLayers] = useState(0);
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState(null);
    const [copied, setCopied] = useState(false);
    const [copiedKey, setCopiedKey] = useState(false);
    const [autoStart, setAutoStart] = useState(false);
    const [showApiKey, setShowApiKey] = useState(false);

    // Fetch initial status
    useEffect(() => {
        if (!window.electron?.httpServer) return;
        
        const fetchStatus = async () => {
            try {
                const status = await window.electron.httpServer.getStatus();
                setServerStatus(status);
                setPort(status.port || 3000);
                setNGpuLayers(status.nGpuLayers || 0);
                
                const settings = await window.electron.httpServer.getSettings();
                setAutoStart(settings.autoStart || false);
            } catch (err) {
                console.error('Failed to fetch server status:', err);
            }
        };
        
        fetchStatus();
        
        // Listen for status changes
        const removeListener = window.electron.httpServer.onStatusChanged((status) => {
            setServerStatus(status);
        });
        
        return () => {
            if (removeListener) removeListener();
        };
    }, []);

    const handleToggleServer = useCallback(async () => {
        if (!window.electron?.httpServer) return;
        
        setIsLoading(true);
        setError(null);
        
        try {
            if (serverStatus.running) {
                const result = await window.electron.httpServer.stop();
                if (!result.success) {
                    setError(result.error || 'Failed to stop server');
                }
            } else {
                const result = await window.electron.httpServer.start({ port, nGpuLayers });
                if (!result.success) {
                    setError(result.error || 'Failed to start server');
                }
            }
            
            // Refresh status
            const status = await window.electron.httpServer.getStatus();
            setServerStatus(status);
        } catch (err) {
            setError(err.message);
        } finally {
            setIsLoading(false);
        }
    }, [serverStatus.running, port]);

    const handlePortChange = useCallback((e) => {
        const value = parseInt(e.target.value) || 3000;
        setPort(Math.max(1, Math.min(65535, value)));
    }, []);

    const handleAutoStartChange = useCallback(async (checked) => {
        if (!window.electron?.httpServer) return;
        
        try {
            await window.electron.httpServer.setAutoStart(checked);
            setAutoStart(checked);
        } catch (err) {
            console.error('Failed to update auto-start setting:', err);
        }
    }, []);

    const handleApiKeyToggle = useCallback(async (checked) => {
        if (!window.electron?.httpServer) return;
        
        try {
            const result = await window.electron.httpServer.setApiKeyEnabled(checked);
            const status = await window.electron.httpServer.getStatus();
            setServerStatus(status);
        } catch (err) {
            console.error('Failed to toggle API key:', err);
        }
    }, []);

    const handleRegenerateApiKey = useCallback(async () => {
        if (!window.electron?.httpServer) return;
        
        try {
            await window.electron.httpServer.regenerateApiKey();
            const status = await window.electron.httpServer.getStatus();
            setServerStatus(status);
        } catch (err) {
            console.error('Failed to regenerate API key:', err);
        }
    }, []);

    const copyApiKey = useCallback(() => {
        if (!serverStatus.apiKey) return;
        navigator.clipboard.writeText(serverStatus.apiKey).then(() => {
            setCopiedKey(true);
            setTimeout(() => setCopiedKey(false), 2000);
        });
    }, [serverStatus.apiKey]);

    const copyEndpoint = useCallback(() => {
        const endpoint = `http://localhost:${serverStatus.port}/generate`;
        navigator.clipboard.writeText(endpoint).then(() => {
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
        });
    }, [serverStatus.port]);

    const exampleCurl = serverStatus.apiKeyEnabled && serverStatus.apiKey
        ? `curl -X POST http://localhost:${serverStatus.port}/generate \\
  -H "Content-Type: application/json" \\
  -H "Authorization: Bearer ${serverStatus.apiKey}" \\
  -d '{"prompt": "Hello, how are you?", "params": {"temperature": 0.7, "n_predict": 256}}'`
        : `curl -X POST http://localhost:${serverStatus.port}/generate \\
  -H "Content-Type: application/json" \\
  -d '{"prompt": "Hello, how are you?", "params": {"temperature": 0.7, "n_predict": 256}}'`;

    return (
        <div className="container mx-auto mt-3 mb-5 px-4">
            <Card>
                <CardHeader>
                    <div className="flex items-center gap-2">
                        <GlobeIcon className="h-6 w-6" />
                        <CardTitle>{t("HttpServer:title") || "HTTP API Server"}</CardTitle>
                    </div>
                    <CardDescription>
                        {t("HttpServer:description") || "Enable external access to BitNet model inference via HTTP API. This allows other applications, scripts, or browsers to query the model."}
                    </CardDescription>
                </CardHeader>
                <CardContent className="space-y-6">
                    {/* Server Status */}
                    <div className="flex items-center justify-between p-4 bg-muted rounded-lg">
                        <div className="flex items-center gap-3">
                            <div className={`w-3 h-3 rounded-full ${serverStatus.running ? 'bg-green-500 animate-pulse' : 'bg-gray-400'}`} />
                            <div>
                                <p className="font-medium">
                                    {serverStatus.running 
                                        ? (t("HttpServer:running") || "Server Running") 
                                        : (t("HttpServer:stopped") || "Server Stopped")}
                                </p>
                                {serverStatus.running && (
                                    <p className="text-sm text-muted-foreground">
                                        Port: {serverStatus.port}
                                    </p>
                                )}
                            </div>
                        </div>
                        <Badge variant={serverStatus.running ? "default" : "secondary"}>
                            {serverStatus.running ? "Active" : "Inactive"}
                        </Badge>
                    </div>

                    {/* Error Alert */}
                    {error && (
                        <Alert variant="destructive">
                            <Cross2Icon className="h-4 w-4" />
                            <AlertTitle>Error</AlertTitle>
                            <AlertDescription>{error}</AlertDescription>
                        </Alert>
                    )}

                    {/* Model Status */}
                    {!serverStatus.modelName && (
                        <Alert>
                            <AlertTitle>{t("HttpServer:noModel") || "No Model Loaded"}</AlertTitle>
                            <AlertDescription>
                                {t("HttpServer:loadModelFirst") || "Please load a model in the Chat tab first before starting the server."}
                            </AlertDescription>
                        </Alert>
                    )}

                    {/* Server Configuration */}
                    <div className="space-y-4">
                        <div className="grid grid-cols-2 gap-4">
                            <div className="space-y-2">
                                <Label htmlFor="port">{t("HttpServer:port") || "Port"}</Label>
                                <Input
                                    id="port"
                                    type="number"
                                    value={port}
                                    onChange={handlePortChange}
                                    disabled={serverStatus.running}
                                    min={1}
                                    max={65535}
                                />
                            </div>
                            <div className="space-y-2">
                                <Label>{t("HttpServer:gpuLayers") || "GPU Layers"}</Label>
                                <select
                                    value={nGpuLayers}
                                    onChange={(e) => setNGpuLayers(parseInt(e.target.value))}
                                    disabled={serverStatus.running}
                                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
                                    data-testid="gpu-layers-select"
                                >
                                    <option value="0">{t("HttpServer:cpuOnly") || "0 (CPU Only)"}</option>
                                    <option value="-1">{t("HttpServer:allGpu") || "-1 (All on GPU)"}</option>
                                    <option value="8">8 layers</option>
                                    <option value="16">16 layers</option>
                                    <option value="24">24 layers</option>
                                    <option value="32">32 layers</option>
                                    <option value="48">48 layers</option>
                                </select>
                            </div>
                        </div>

                        {/* GPU Info */}
                        {nGpuLayers !== 0 && (
                            <Alert>
                                <AlertTitle>{t("HttpServer:gpuNote") || "GPU Acceleration"}</AlertTitle>
                                <AlertDescription>
                                    {t("HttpServer:gpuNoteDesc") || "Requires CUDA, Vulkan, or Metal-enabled llama-cli build. Download GPU-enabled binaries from the BitNet releases."}
                                </AlertDescription>
                            </Alert>
                        )}

                        {/* Auto-start toggle */}
                        <div className="flex items-center justify-between">
                            <div className="space-y-0.5">
                                <Label>{t("HttpServer:autoStart") || "Auto-start on app launch"}</Label>
                                <p className="text-sm text-muted-foreground">
                                    {t("HttpServer:autoStartDesc") || "Automatically start the server when the app opens"}
                                </p>
                            </div>
                            <Switch
                                checked={autoStart}
                                onCheckedChange={handleAutoStartChange}
                            />
                        </div>

                        {/* API Key Authentication */}
                        <div className="space-y-4 pt-4 border-t">
                            <div className="flex items-center justify-between">
                                <div className="space-y-0.5">
                                    <div className="flex items-center gap-2">
                                        {serverStatus.apiKeyEnabled ? (
                                            <LockClosedIcon className="h-4 w-4 text-green-500" />
                                        ) : (
                                            <LockOpen1Icon className="h-4 w-4 text-muted-foreground" />
                                        )}
                                        <Label>{t("HttpServer:apiKeyAuth") || "API Key Authentication"}</Label>
                                    </div>
                                    <p className="text-sm text-muted-foreground">
                                        {t("HttpServer:apiKeyAuthDesc") || "Require Bearer token for API access (except /health)"}
                                    </p>
                                </div>
                                <Switch
                                    checked={serverStatus.apiKeyEnabled}
                                    onCheckedChange={handleApiKeyToggle}
                                    data-testid="api-key-toggle"
                                />
                            </div>

                            {serverStatus.apiKeyEnabled && serverStatus.apiKey && (
                                <div className="space-y-2">
                                    <Label>{t("HttpServer:yourApiKey") || "Your API Key"}</Label>
                                    <div className="flex gap-2">
                                        <div className="relative flex-1">
                                            <Input
                                                type={showApiKey ? "text" : "password"}
                                                value={serverStatus.apiKey}
                                                readOnly
                                                className="pr-20 font-mono text-sm"
                                            />
                                            <Button
                                                variant="ghost"
                                                size="sm"
                                                className="absolute right-1 top-1/2 -translate-y-1/2 h-7 px-2"
                                                onClick={() => setShowApiKey(!showApiKey)}
                                            >
                                                {showApiKey ? (
                                                    <EyeClosedIcon className="h-4 w-4" />
                                                ) : (
                                                    <EyeOpenIcon className="h-4 w-4" />
                                                )}
                                            </Button>
                                        </div>
                                        <Button
                                            variant="outline"
                                            size="sm"
                                            onClick={copyApiKey}
                                            className="px-3"
                                            data-testid="copy-api-key-btn"
                                        >
                                            {copiedKey ? <CheckIcon className="h-4 w-4" /> : <CopyIcon className="h-4 w-4" />}
                                        </Button>
                                        <Button
                                            variant="outline"
                                            size="sm"
                                            onClick={handleRegenerateApiKey}
                                            className="px-3"
                                            title={t("HttpServer:regenerateKey") || "Generate new key"}
                                            data-testid="regenerate-api-key-btn"
                                        >
                                            <ReloadIcon className="h-4 w-4" />
                                        </Button>
                                    </div>
                                    <p className="text-xs text-muted-foreground">
                                        {t("HttpServer:apiKeyUsage") || "Include in requests: Authorization: Bearer <your-api-key>"}
                                    </p>
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Toggle Button */}
                    <Button
                        onClick={handleToggleServer}
                        disabled={isLoading}
                        variant={serverStatus.running ? "destructive" : "default"}
                        className="w-full"
                        data-testid="toggle-server-btn"
                    >
                        {isLoading ? (
                            <span className="flex items-center gap-2">
                                <ReloadIcon className="animate-spin" />
                                {serverStatus.running ? "Stopping..." : "Starting..."}
                            </span>
                        ) : serverStatus.running ? (
                            <span className="flex items-center gap-2">
                                <Cross2Icon /> {t("HttpServer:stopServer") || "Stop Server"}
                            </span>
                        ) : (
                            <span className="flex items-center gap-2">
                                <CheckIcon /> {t("HttpServer:startServer") || "Start Server"}
                            </span>
                        )}
                    </Button>

                    {/* API Documentation when running */}
                    {serverStatus.running && (
                        <div className="space-y-4 pt-4 border-t">
                            <h3 className="font-semibold">{t("HttpServer:apiEndpoints") || "API Endpoints"}</h3>
                            
                            <div className="space-y-2">
                                <div className="flex items-center justify-between p-2 bg-muted rounded">
                                    <code className="text-sm">GET /health</code>
                                    <span className="text-sm text-muted-foreground">Health check</span>
                                </div>
                                <div className="flex items-center justify-between p-2 bg-muted rounded">
                                    <code className="text-sm">GET /info</code>
                                    <span className="text-sm text-muted-foreground">Server info</span>
                                </div>
                                <div className="flex items-center justify-between p-2 bg-muted rounded">
                                    <div className="flex items-center gap-2">
                                        <code className="text-sm">POST /generate</code>
                                        <Button
                                            variant="ghost"
                                            size="sm"
                                            onClick={copyEndpoint}
                                            className="h-6 px-2"
                                        >
                                            {copied ? <CheckIcon className="h-3 w-3" /> : <CopyIcon className="h-3 w-3" />}
                                        </Button>
                                    </div>
                                    <span className="text-sm text-muted-foreground">Generate text</span>
                                </div>
                            </div>

                            <div className="space-y-2">
                                <h4 className="font-medium text-sm">{t("HttpServer:exampleRequest") || "Example Request"}</h4>
                                <pre className="p-3 bg-neutral-900 text-neutral-100 rounded-lg text-xs overflow-x-auto">
                                    {exampleCurl}
                                </pre>
                            </div>

                            <div className="space-y-2">
                                <h4 className="font-medium text-sm">{t("HttpServer:requestBody") || "Request Body Schema"}</h4>
                                <pre className="p-3 bg-neutral-900 text-neutral-100 rounded-lg text-xs overflow-x-auto">
{`{
  "prompt": "string (required)",
  "params": {
    "temperature": 0.7,    // 0.0 - 2.0
    "n_predict": 512,      // max tokens
    "threads": 4,          // CPU threads
    "ctx_size": 2048       // context size
  }
}`}
                                </pre>
                            </div>
                        </div>
                    )}

                    {/* Current Model Info */}
                    {serverStatus.modelName && (
                        <div className="pt-4 border-t">
                            <h3 className="font-semibold mb-2">{t("HttpServer:currentModel") || "Current Model"}</h3>
                            <div className="p-3 bg-muted rounded-lg">
                                <p className="text-sm font-mono truncate" title={serverStatus.modelPath}>
                                    {serverStatus.modelName}
                                </p>
                            </div>
                        </div>
                    )}
                </CardContent>
            </Card>
        </div>
    );
}
