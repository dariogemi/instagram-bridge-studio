import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  Image as ImageIcon,
  Inbox,
  Instagram,
  MessageSquare,
  RefreshCw,
  Send,
  Settings,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import {
  ActivityLog,
  api,
  CommentItem,
  DMItem,
  DraftItem,
  SettingsResponse,
  StatusResponse,
} from "./api";

type Tab = "overview" | "drafts" | "inbox" | "publish" | "logs";

export default function App() {
  const [tab, setTab] = useState<Tab>("overview");
  const [status, setStatus] = useState<StatusResponse | null>(null);
  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [drafts, setDrafts] = useState<DraftItem[]>([]);
  const [dms, setDms] = useState<DMItem[]>([]);
  const [comments, setComments] = useState<CommentItem[]>([]);
  const [logs, setLogs] = useState<ActivityLog[]>([]);
  const [toast, setToast] = useState<{ type: "ok" | "err"; msg: string } | null>(null);
  const [loading, setLoading] = useState(false);

  // Settings form
  const [appId, setAppId] = useState("");
  const [appSecret, setAppSecret] = useState("");
  const [publicBaseUrl, setPublicBaseUrl] = useState("");
  const [verifyToken, setVerifyToken] = useState("");
  const [manualToken, setManualToken] = useState("");
  const [igUserId, setIgUserId] = useState("");

  // Draft editing
  const [editingDraftId, setEditingDraftId] = useState<number | null>(null);
  const [editingText, setEditingText] = useState("");

  // Publisher form
  const [pubMediaUrl, setPubMediaUrl] = useState("");
  const [pubMediaType, setPubMediaType] = useState<"IMAGE" | "REELS" | "STORIES">("IMAGE");
  const [pubCaption, setPubCaption] = useState("");

  // Quick reply modal state
  const [replyTarget, setReplyTarget] = useState<{
    kind: "dm" | "comment_reply";
    target_id: string;
    target_label: string;
    original: string;
  } | null>(null);
  const [replyText, setReplyText] = useState("");

  const notify = (msg: string, type: "ok" | "err" = "ok") => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 4000);
  };

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [st, cfg, dr, dmRes, cmRes, lgRes] = await Promise.all([
        api.getStatus(),
        api.getSettings(),
        api.listDrafts(),
        api.listDMs(),
        api.listComments(),
        api.getLogs(),
      ]);
      setStatus(st);
      setSettings(cfg);
      setAppId(cfg.meta_app_id);
      setPublicBaseUrl(cfg.public_base_url);
      setVerifyToken(cfg.webhook_verify_token);
      setIgUserId(cfg.ig_user_id);
      setDrafts(dr.items);
      setDms(dmRes.items);
      setComments(cmRes.items);
      setLogs(lgRes.items);
    } catch (e) {
      notify((e as Error).message, "err");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const copyText = (val: string) => {
    navigator.clipboard.writeText(val);
    notify("Copiado al portapapeles");
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const payload: Record<string, string> = {
        meta_app_id: appId,
        public_base_url: publicBaseUrl,
        webhook_verify_token: verifyToken,
        ig_user_id: igUserId,
      };
      if (appSecret.trim()) payload.meta_app_secret = appSecret.trim();
      if (manualToken.trim()) payload.access_token = manualToken.trim();
      await api.saveSettings(payload);
      setAppSecret("");
      setManualToken("");
      notify("Configuración guardada");
      await loadAll();
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const handleStartOAuth = async () => {
    try {
      const { url } = await api.getOAuthUrl();
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const handleSyncProfile = async () => {
    try {
      await api.syncProfile();
      notify("Perfil sincronizado con Meta");
      await loadAll();
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const handleRefreshToken = async () => {
    try {
      const res = await api.refreshToken();
      if (res.refreshed) notify("Token renovado por 60 días");
      else notify(`No se renovó: ${res.error || res.reason || "OK"}`, "err");
      await loadAll();
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const handleApproveDraft = async (id: number) => {
    try {
      await api.approveDraft(id);
      notify(`Borrador #${id} aprobado y enviado a Instagram`);
      await loadAll();
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const handleRejectDraft = async (id: number) => {
    try {
      await api.rejectDraft(id);
      notify(`Borrador #${id} rechazado`);
      await loadAll();
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const handleSaveDraftEdit = async (id: number) => {
    try {
      await api.patchDraft(id, { text: editingText });
      setEditingDraftId(null);
      notify("Borrador actualizado");
      await loadAll();
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const handleUploadFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.uploadMedia(file);
      setPubMediaUrl(res.public_url);
      if (file.type.startsWith("video/")) setPubMediaType("REELS");
      notify(`Archivo subido: ${res.filename}`);
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const handleCreatePostDraft = async () => {
    if (!pubMediaUrl.trim()) return notify("Indicá o subí una imagen/video primero", "err");
    try {
      await api.createDraft({
        kind: "post",
        text: pubCaption,
        media_url: pubMediaUrl.trim(),
        media_type: pubMediaType,
        source: "studio_ui",
      });
      setPubCaption("");
      notify("Borrador de publicación enviado a la cola de aprobación");
      setTab("drafts");
      await loadAll();
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const handlePublishNow = async () => {
    if (!pubMediaUrl.trim()) return notify("Indicá o subí una imagen/video primero", "err");
    try {
      await api.publishDirect({
        media_url: pubMediaUrl.trim(),
        caption: pubCaption,
        media_type: pubMediaType,
      });
      setPubCaption("");
      setPubMediaUrl("");
      notify("Publicado en Instagram");
      await loadAll();
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const handleCreateQuickReplyDraft = async () => {
    if (!replyTarget || !replyText.trim()) return;
    try {
      await api.createDraft({
        kind: replyTarget.kind,
        target_id: replyTarget.target_id,
        target_label: replyTarget.target_label,
        text: replyText.trim(),
        source: "studio_ui",
      });
      setReplyTarget(null);
      setReplyText("");
      notify("Borrador de respuesta creado");
      setTab("drafts");
      await loadAll();
    } catch (err) {
      notify((err as Error).message, "err");
    }
  };

  const pendingCount = status?.counts.pending_drafts ?? 0;
  const unreadCount = (status?.counts.unread_dms ?? 0) + (status?.counts.unread_comments ?? 0);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-tr from-amber-500 via-pink-500 to-purple-600 shadow-lg">
              <Instagram className="h-6 w-6 text-white" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight">Instagram Bridge Studio</h1>
              <p className="text-xs text-slate-400">
                {status?.connected
                  ? `@${status.ig_username || status.ig_user_id} · Conectado`
                  : "Sin conectar · Configurá tu Meta App"}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span
              className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                status?.connected
                  ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30"
                  : "bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/30"
              }`}
            >
              {status?.connected ? "API Oficial Activa" : "Pendiente OAuth"}
            </span>
            <button
              onClick={loadAll}
              disabled={loading}
              className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium hover:bg-slate-700"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Actualizar
            </button>
          </div>
        </div>

        {/* Navigation */}
        <div className="mx-auto flex max-w-6xl gap-1 overflow-x-auto px-4 pb-2">
          {[
            { id: "overview", label: "Resumen y Conexión", icon: Settings },
            {
              id: "drafts",
              label: `Aprobaciones${pendingCount ? ` (${pendingCount})` : ""}`,
              icon: ShieldCheck,
            },
            {
              id: "inbox",
              label: `Inbox${unreadCount ? ` (${unreadCount})` : ""}`,
              icon: Inbox,
            },
            { id: "publish", label: "Publicar", icon: ImageIcon },
            { id: "logs", label: "Logs y MCP", icon: Activity },
          ].map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id as Tab)}
                className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium transition ${
                  active
                    ? "bg-pink-600 text-white shadow"
                    : "text-slate-400 hover:bg-slate-800 hover:text-slate-200"
                }`}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </button>
            );
          })}
        </div>
      </header>

      {/* Toast */}
      {toast && (
        <div
          className={`fixed bottom-4 right-4 z-50 rounded-xl px-4 py-3 text-sm font-medium shadow-xl ${
            toast.type === "ok"
              ? "bg-emerald-600 text-white"
              : "bg-rose-600 text-white"
          }`}
        >
          {toast.msg}
        </div>
      )}

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-6">
        {/* TAB: OVERVIEW & SETUP */}
        {tab === "overview" && (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard
                label="Seguidores"
                value={status?.followers_count ?? "—"}
                sub={status?.ig_username ? `@${status.ig_username}` : "Sin sincronizar"}
              />
              <StatCard
                label="Borradores Pendientes"
                value={status?.counts.pending_drafts ?? 0}
                sub="Cola Human-in-the-Loop"
              />
              <StatCard
                label="DMs / Comentarios sin leer"
                value={`${status?.counts.unread_dms ?? 0} / ${status?.counts.unread_comments ?? 0}`}
                sub="Vía Webhooks de Meta"
              />
              <StatCard
                label="Token Meta"
                value={
                  status?.token_days_remaining != null
                    ? `${status.token_days_remaining} días`
                    : "—"
                }
                sub="Auto-refresh activo"
              />
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <form
                onSubmit={handleSaveSettings}
                className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900 p-5"
              >
                <h2 className="text-base font-semibold">1. Configuración de Meta App</h2>
                <p className="text-xs text-slate-400">
                  Usá <strong>Instagram API with Instagram Login</strong> desde developers.facebook.com.
                </p>

                <div>
                  <label className="mb-1 block text-xs text-slate-300">URL Pública HTTPS (DuckDNS / NGINX)</label>
                  <input
                    value={publicBaseUrl}
                    onChange={(e) => setPublicBaseUrl(e.target.value)}
                    placeholder="https://tu-dominio.duckdns.org:8785"
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs text-slate-300">Meta App ID</label>
                    <input
                      value={appId}
                      onChange={(e) => setAppId(e.target.value)}
                      placeholder="123456789012345"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs text-slate-300">
                      Meta App Secret {settings?.meta_app_secret_configured ? "(guardado)" : ""}
                    </label>
                    <input
                      type="password"
                      value={appSecret}
                      onChange={(e) => setAppSecret(e.target.value)}
                      placeholder="Dejar vacío para mantener"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs text-slate-300">Webhook Verify Token</label>
                  <input
                    value={verifyToken}
                    onChange={(e) => setVerifyToken(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs"
                  />
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs text-slate-300">
                      Instagram Account ID (Unified Login)
                    </label>
                    <input
                      value={igUserId}
                      onChange={(e) => setIgUserId(e.target.value)}
                      placeholder="17841400373860721"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs text-slate-300">
                      Token manual (IGAA... o EAA... de Meta)
                    </label>
                    <input
                      type="password"
                      value={manualToken}
                      onChange={(e) => setManualToken(e.target.value)}
                      placeholder="EAA... / IGAA..."
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                    />
                  </div>
                </div>

                <div className="flex flex-wrap gap-2 pt-2">
                  <button
                    type="submit"
                    className="rounded-lg bg-pink-600 px-4 py-2 text-xs font-semibold text-white hover:bg-pink-500"
                  >
                    Guardar configuración
                  </button>
                  <button
                    type="button"
                    onClick={handleStartOAuth}
                    className="flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-purple-600 to-pink-600 px-4 py-2 text-xs font-semibold text-white hover:opacity-90"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    Conectar con Instagram (OAuth)
                  </button>
                </div>
              </form>

              <div className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900 p-5">
                <h2 className="text-base font-semibold">2. URLs para Meta & Acciones</h2>
                <CopyField
                  label="OAuth Redirect URI"
                  value={status?.oauth_redirect_uri || "Configurá la URL Pública primero"}
                  onCopy={copyText}
                />
                <CopyField
                  label="Meta Webhook Callback URL"
                  value={status?.webhook_url || "Configurá la URL Pública primero"}
                  onCopy={copyText}
                />
                <CopyField
                  label="Webhook Verify Token"
                  value={settings?.webhook_verify_token || ""}
                  onCopy={copyText}
                />
                <div className="flex flex-wrap gap-2 pt-2">
                  <button
                    onClick={handleSyncProfile}
                    className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium hover:bg-slate-700"
                  >
                    Sincronizar perfil
                  </button>
                  <button
                    onClick={handleRefreshToken}
                    className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium hover:bg-slate-700"
                  >
                    Renovar token ahora
                  </button>
                </div>
              </div>
            </div>
          </>
        )}

        {/* TAB: APPROVAL QUEUE (DRAFTS) */}
        {tab === "drafts" && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold">Cola de Aprobación (Human-in-the-Loop)</h2>
            {drafts.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-800 p-8 text-center text-sm text-slate-400">
                No hay borradores todavía. Cuando tu IA proponga responder un DM, comentario o publicar un post, aparecerá aquí y en Telegram/WhatsApp.
              </div>
            ) : (
              drafts.map((d) => (
                <div
                  key={d.id}
                  className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-slate-800 px-2 py-0.5 text-xs font-mono">
                        #{d.id}
                      </span>
                      <span className="rounded-md bg-purple-500/20 px-2 py-0.5 text-xs font-semibold text-purple-300">
                        {d.kind === "dm"
                          ? "DM"
                          : d.kind === "comment_reply"
                          ? "Comentario"
                          : `Publicación (${d.media_type})`}
                      </span>
                      {d.target_label && (
                        <span className="text-xs text-slate-400">→ {d.target_label}</span>
                      )}
                      <span className="text-xs text-slate-500">origen: {d.source}</span>
                    </div>
                    <StatusPill status={d.status} />
                  </div>

                  {d.media_url && (
                    <div className="text-xs text-sky-400 break-all">Media: {d.media_url}</div>
                  )}

                  {editingDraftId === d.id ? (
                    <div className="space-y-2">
                      <textarea
                        rows={3}
                        value={editingText}
                        onChange={(e) => setEditingText(e.target.value)}
                        className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-sm"
                      />
                      <div className="flex gap-2">
                        <button
                          onClick={() => handleSaveDraftEdit(d.id)}
                          className="rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white"
                        >
                          Guardar cambio
                        </button>
                        <button
                          onClick={() => setEditingDraftId(null)}
                          className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs"
                        >
                          Cancelar
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className="whitespace-pre-wrap rounded-xl bg-slate-950 p-3 text-sm text-slate-200">
                      {d.text || "(sin texto)"}
                    </p>
                  )}

                  {d.error_message && (
                    <p className="text-xs text-rose-400">Error: {d.error_message}</p>
                  )}

                  <div className="flex flex-wrap gap-2">
                    {d.status === "pending" && (
                      <>
                        <button
                          onClick={() => handleApproveDraft(d.id)}
                          className="flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
                        >
                          <Check className="h-3.5 w-3.5" /> Aprobar y Enviar
                        </button>
                        <button
                          onClick={() => {
                            setEditingDraftId(d.id);
                            setEditingText(d.text);
                          }}
                          className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs hover:bg-slate-700"
                        >
                          Editar
                        </button>
                        <button
                          onClick={() => handleRejectDraft(d.id)}
                          className="flex items-center gap-1 rounded-lg bg-rose-600/20 px-3 py-1.5 text-xs font-semibold text-rose-300 hover:bg-rose-600/30"
                        >
                          <X className="h-3.5 w-3.5" /> Rechazar
                        </button>
                      </>
                    )}
                    <button
                      onClick={async () => {
                        await api.deleteDraft(d.id);
                        loadAll();
                      }}
                      className="ml-auto flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs text-slate-500 hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* TAB: INBOX */}
        {tab === "inbox" && (
          <div className="grid gap-6 lg:grid-cols-2">
            <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-5">
              <h2 className="flex items-center gap-2 text-base font-semibold">
                <MessageSquare className="h-4 w-4 text-pink-400" /> Mensajes Directos (DMs)
              </h2>
              {dms.length === 0 ? (
                <p className="text-xs text-slate-400">Sin DMs registrados aún.</p>
              ) : (
                dms.map((m) => (
                  <div key={m.id} className="space-y-1.5 rounded-xl bg-slate-950 p-3 text-sm">
                    <div className="flex items-center justify-between text-xs text-slate-400">
                      <span>
                        {m.direction === "outbound" ? "Tú →" : "De:"}{" "}
                        <strong>{m.sender_username || m.sender_id}</strong>
                      </span>
                      <span>{m.status}</span>
                    </div>
                    <p className="text-slate-200">{m.text || "(adjunto)"}</p>
                    {m.direction === "inbound" && (
                      <div className="flex gap-2 pt-1">
                        <button
                          onClick={() =>
                            setReplyTarget({
                              kind: "dm",
                              target_id: m.sender_id,
                              target_label: m.sender_username || m.sender_id,
                              original: m.text,
                            })
                          }
                          className="rounded bg-pink-600/20 px-2 py-1 text-xs text-pink-300 hover:bg-pink-600/30"
                        >
                          Crear borrador de respuesta
                        </button>
                        {m.status === "unread" && (
                          <button
                            onClick={async () => {
                              await api.markDM(m.id, "read");
                              loadAll();
                            }}
                            className="rounded bg-slate-800 px-2 py-1 text-xs text-slate-300"
                          >
                            Marcar leído
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                ))
              )}
            </section>

            <section className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-5">
              <h2 className="flex items-center gap-2 text-base font-semibold">
                <CheckCircle2 className="h-4 w-4 text-purple-400" /> Comentarios y Menciones
              </h2>
              {comments.length === 0 ? (
                <p className="text-xs text-slate-400">Sin comentarios ni menciones aún.</p>
              ) : (
                comments.map((c) => (
                  <div key={c.id} className="space-y-1.5 rounded-xl bg-slate-950 p-3 text-sm">
                    <div className="flex items-center justify-between text-xs text-slate-400">
                      <span>
                        <strong>@{c.author_username || "usuario"}</strong> ({c.kind})
                      </span>
                      <span>{c.status}</span>
                    </div>
                    <p className="text-slate-200">{c.text}</p>
                    <div className="flex gap-2 pt-1">
                      <button
                        onClick={() =>
                          setReplyTarget({
                            kind: "comment_reply",
                            target_id: c.external_id,
                            target_label: `@${c.author_username || c.external_id}`,
                            original: c.text,
                          })
                        }
                        className="rounded bg-purple-600/20 px-2 py-1 text-xs text-purple-300 hover:bg-purple-600/30"
                      >
                        Crear borrador de respuesta
                      </button>
                      {c.status === "unread" && (
                        <button
                          onClick={async () => {
                            await api.markComment(c.id, "read");
                            loadAll();
                          }}
                          className="rounded bg-slate-800 px-2 py-1 text-xs text-slate-300"
                        >
                          Marcar leído
                        </button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </section>
          </div>
        )}

        {/* TAB: PUBLISH */}
        {tab === "publish" && (
          <div className="max-w-2xl space-y-4 rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <h2 className="text-base font-semibold">Publicar Foto o Reel en Instagram</h2>
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium hover:bg-slate-700">
                <Upload className="h-4 w-4" />
                Subir archivo local (Media Staging)
                <input type="file" accept="image/*,video/*" onChange={handleUploadFile} className="hidden" />
              </label>
              <select
                value={pubMediaType}
                onChange={(e) => setPubMediaType(e.target.value as "IMAGE" | "REELS" | "STORIES")}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs"
              >
                <option value="IMAGE">Foto (IMAGE)</option>
                <option value="REELS">Video / Reel (REELS)</option>
                <option value="STORIES">Historia (STORIES)</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">URL pública HTTPS de la imagen/video</label>
              <input
                value={pubMediaUrl}
                onChange={(e) => setPubMediaUrl(e.target.value)}
                placeholder="https://tu-dominio.duckdns.org:8785/public/media/..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">Caption y hashtags</label>
              <textarea
                rows={4}
                value={pubCaption}
                onChange={(e) => setPubCaption(e.target.value)}
                placeholder="Escribí el caption o dejá que tu IA cree el borrador..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                onClick={handleCreatePostDraft}
                className="flex items-center gap-1.5 rounded-lg bg-pink-600 px-4 py-2 text-xs font-semibold text-white hover:bg-pink-500"
              >
                <ShieldCheck className="h-4 w-4" /> Crear borrador para aprobación
              </button>
              <button
                onClick={handlePublishNow}
                className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-xs font-semibold hover:bg-slate-700"
              >
                <Send className="h-4 w-4" /> Publicar ahora
              </button>
            </div>
          </div>
        )}

        {/* TAB: LOGS & MCP */}
        {tab === "logs" && (
          <div className="space-y-6">
            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
              <h2 className="text-base font-semibold">Endpoint MCP para Agentes de IA</h2>
              <p className="text-xs text-slate-400">
                Conectá este endpoint en la integración nativa <strong>MCP</strong> de Home Assistant o en <strong>OpenCode</strong> para que tu IA lea DMs/comentarios y cree borradores automáticamente.
              </p>
              <CopyField
                label="MCP Endpoint (Streamable HTTP JSON-RPC)"
                value="http://local-instagram-bridge:8785/mcp"
                onCopy={copyText}
              />
              <div className="text-xs text-slate-400">
                Eventos de HA emitidos: <code>instagram_studio_dm_received</code>,{" "}
                <code>instagram_studio_comment_received</code>,{" "}
                <code>instagram_studio_mention_received</code>,{" "}
                <code>instagram_studio_draft_created</code>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-2">
              <h2 className="text-base font-semibold">Actividad reciente</h2>
              <div className="max-h-96 space-y-1.5 overflow-y-auto font-mono text-xs">
                {logs.map((l) => (
                  <div key={l.id} className="flex gap-2 rounded bg-slate-950 px-2.5 py-1.5">
                    <span className="text-slate-500">{l.created_at.slice(11, 19)}</span>
                    <span className="text-pink-400">[{l.category}]</span>
                    <span className={l.level === "error" ? "text-rose-400" : "text-slate-200"}>
                      {l.message}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Quick Reply Modal */}
      {replyTarget && (
        <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-lg space-y-3 rounded-2xl border border-slate-700 bg-slate-900 p-5">
            <h3 className="text-sm font-semibold">
              Borrador de respuesta para {replyTarget.target_label}
            </h3>
            <p className="rounded-lg bg-slate-950 p-2 text-xs text-slate-400">
              “{replyTarget.original}”
            </p>
            <textarea
              rows={3}
              value={replyText}
              onChange={(e) => setReplyText(e.target.value)}
              placeholder="Escribí tu respuesta..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2.5 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setReplyTarget(null)}
                className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs"
              >
                Cancelar
              </button>
              <button
                onClick={handleCreateQuickReplyDraft}
                className="rounded-lg bg-pink-600 px-4 py-1.5 text-xs font-semibold text-white"
              >
                Enviar a cola de aprobación
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function StatCard({
  label,
  value,
  sub,
}: {
  label: string;
  value: string | number;
  sub: string;
}) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900 p-4">
      <div className="text-xs text-slate-400">{label}</div>
      <div className="mt-1 text-2xl font-bold">{value}</div>
      <div className="mt-1 text-xs text-slate-500">{sub}</div>
    </div>
  );
}

function CopyField({
  label,
  value,
  onCopy,
}: {
  label: string;
  value: string;
  onCopy: (v: string) => void;
}) {
  return (
    <div>
      <label className="mb-1 block text-xs text-slate-400">{label}</label>
      <div className="flex gap-2">
        <input
          readOnly
          value={value}
          className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 font-mono text-xs text-slate-300"
        />
        <button
          type="button"
          onClick={() => onCopy(value)}
          className="rounded-lg border border-slate-700 bg-slate-800 px-2.5 hover:bg-slate-700"
        >
          <Copy className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}

function StatusPill({ status }: { status: DraftItem["status"] }) {
  const styles: Record<DraftItem["status"], string> = {
    pending: "bg-amber-500/20 text-amber-300",
    sent: "bg-emerald-500/20 text-emerald-300",
    rejected: "bg-slate-700 text-slate-300",
    failed: "bg-rose-500/20 text-rose-300",
  };
  return (
    <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${styles[status]}`}>
      {status}
    </span>
  );
}
