"use client";

import { useEffect, useState } from "react";
import { useDialogs } from "./dialogs";
import { Pill, ResourceManager } from "./resource-manager";
import { adminCall, send } from "@/lib/admin-api";

type Lesson = { id: string; class_id: string; class_name: string; title: string; has_video: boolean; is_published: boolean } & Record<string, unknown>;

/** Recorded lessons per class. Videos are private: only students enrolled in the class can watch them. */
export function LessonsScreen() {
  const dialogs = useDialogs();
  const [classes, setClasses] = useState<{ value: string; label: string }[]>([]);
  const [version, setVersion] = useState(0);
  const [busy, setBusy] = useState<string | null>(null);
  useEffect(() => {
    adminCall<{ id: string; name: string }[]>("/admin/classes").then((c) => setClasses(c.map((x) => ({ value: x.id, label: x.name })))).catch(() => {});
  }, []);

  async function upload(l: Lesson, file: File) {
    setBusy(l.id);
    try {
      const pre = await adminCall<{ key: string; upload_url: string; fields: Record<string, string> }>(`/admin/lessons/${l.id}/video/presign`, send("POST", { content_type: "video/mp4", size: file.size }));
      const form = new FormData();
      Object.entries(pre.fields).forEach(([k, v]) => form.append(k, v));
      form.append("file", file); // must be last
      const up = await fetch(pre.upload_url, { method: "POST", body: form });
      if (!up.ok) throw new Error("The upload to storage failed. Please try again.");
      await adminCall(`/admin/lessons/${l.id}/video/complete`, send("POST", { key: pre.key }));
      setVersion((v) => v + 1);
    } catch (e) {
      await dialogs.confirm({ title: "Could not upload the video", message: (e as Error).message, confirmLabel: "OK" });
    } finally {
      setBusy(null);
    }
  }

  return (
    <ResourceManager<Lesson>
      key={version}
      title="Class videos"
      noun="lesson"
      path="/admin/lessons"
      updateMethod="PUT"
      defaults={{ sort_order: 0, is_published: false }}
      columns={[
        { header: "Lesson", cell: (l) => <><strong>{l.title}</strong><br /><span className="text-body-muted">{l.class_name}</span></> },
        { header: "Video", cell: (l) => (l.has_video ? "Uploaded" : "Not yet") },
        { header: "Status", cell: (l) => <Pill on={l.is_published} yes="Live" no="Draft" /> },
      ]}
      fields={() => [
        { name: "class_id", label: "Class", type: "select", required: true, options: classes },
        { name: "title", label: "Lesson title", required: true },
        { name: "description", label: "Short description (optional)", type: "textarea" },
        { name: "sort_order", label: "Order", type: "number", min: 0 },
        { name: "is_published", label: "Live for enrolled students", type: "checkbox", help: "Upload the video first (button on the lesson row), then switch this on." },
      ]}
      toPayload={(v) => ({ ...v, sort_order: Number(v.sort_order ?? 0) })}
      rowActions={(l) => (
        <label className="inline-flex min-h-11 cursor-pointer items-center rounded-full border border-edge px-4 text-sm font-semibold text-heading focus-within:outline focus-within:outline-2">
          {busy === l.id ? "Uploading…" : l.has_video ? "Replace video" : "Upload video (MP4)"}
          <input type="file" accept="video/mp4" className="sr-only" disabled={busy !== null} onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void upload(l, f); }} />
        </label>
      )}
    />
  );
}
