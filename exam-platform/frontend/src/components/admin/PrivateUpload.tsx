/**
 * PrivateUpload.tsx — Admin private corpus upload UI.
 *
 * Upload form: PDF file selector, metadata fields (board, subject,
 * qualification_level, year, session, component, document_type).
 * Uploads to private segment, triggers extraction pipeline.
 * Progress indicator + success/error feedback.
 */

import { useRef, useState } from "react";

const EXAM_BOARDS = ["AQA", "OCR", "Edexcel", "WJEC", "CCEA", "CAIE"];
const QUALIFICATION_LEVELS = ["GCSE", "AS_Level", "A_Level", "IGCSE"];
const DOCUMENT_TYPES = [
  "PastPaper",
  "MarkScheme",
  "ExaminerReport",
  "SpecimenPaper",
  "GradeBoundaries",
  "ReferenceSupplement",
];
const SESSIONS = ["January", "MayJune", "OctoberNovember", "Specimen"];

interface UploadResult {
  resource_id: number;
  title: string;
  extraction_status: string;
  message: string;
}

import { getAuthHeaders, API_BASE } from "../../services/api";


async function uploadPrivatePDF(
  file: File,
  metadata: Record<string, string>
): Promise<UploadResult> {
  const formData = new FormData();
  formData.append("file", file);
  for (const [key, value] of Object.entries(metadata)) {
    if (value) formData.append(key, value);
  }
  const res = await fetch(`${API_BASE}/admin/upload`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Upload failed" }));
    throw new Error(err.detail ?? "Upload failed");
  }
  return res.json();
}

export function PrivateUpload() {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [metadata, setMetadata] = useState({
    board: "",
    subject: "",
    qualification_level: "",
    year: "",
    session: "",
    component: "",
    document_type: "PastPaper",
  });
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [result, setResult] = useState<UploadResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null;
    if (f && f.type !== "application/pdf") {
      setError("Only PDF files are accepted.");
      setFile(null);
      return;
    }
    setFile(f);
    setError(null);
    setResult(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) { setError("Please select a PDF file."); return; }
    if (!metadata.board || !metadata.subject || !metadata.qualification_level) {
      setError("Board, subject, and qualification level are required.");
      return;
    }

    setUploading(true);
    setProgress(10);
    setError(null);
    setResult(null);

    try {
      // Simulate progress while uploading
      const progressInterval = setInterval(() => {
        setProgress((p) => Math.min((p ?? 10) + 15, 85));
      }, 400);

      const uploadResult = await uploadPrivatePDF(file, {
        board: metadata.board,
        subject: metadata.subject,
        qualification_level: metadata.qualification_level,
        year: metadata.year,
        session: metadata.session,
        component: metadata.component,
        document_type: metadata.document_type,
      });

      clearInterval(progressInterval);
      setProgress(100);
      setResult(uploadResult);

      // Reset form
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      setMetadata({
        board: "",
        subject: "",
        qualification_level: "",
        year: "",
        session: "",
        component: "",
        document_type: "PastPaper",
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setUploading(false);
      setTimeout(() => setProgress(null), 2000);
    }
  };

  const set = (key: keyof typeof metadata) => (e: React.ChangeEvent<HTMLSelectElement | HTMLInputElement>) =>
    setMetadata((prev) => ({ ...prev, [key]: e.target.value }));

  return (
    <section aria-label="Private corpus upload">
      <div className="mb-4">
        <h2 className="text-xl font-bold text-gray-900">Private Corpus Upload</h2>
        <p className="text-sm text-gray-500 mt-0.5">
          Upload institutional PDFs to the private segment. Extraction pipeline runs automatically.
        </p>
      </div>

      <div className="max-w-2xl">
        <form onSubmit={handleSubmit} className="border border-gray-200 rounded-lg p-6 bg-white space-y-4">
          {/* File selector */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              PDF file <span className="text-red-500">*</span>
            </label>
            <input
              ref={fileInputRef}
              type="file"
              accept="application/pdf"
              onChange={handleFileChange}
              className="block w-full text-sm text-gray-700 border border-gray-300 rounded px-3 py-2 file:mr-3 file:py-1 file:px-3 file:rounded file:border-0 file:text-sm file:font-medium file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
              aria-required="true"
            />
            {file && (
              <p className="text-xs text-gray-500 mt-1">
                Selected: {file.name} ({(file.size / 1024).toFixed(0)} KB)
              </p>
            )}
          </div>

          {/* Metadata fields */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Exam board <span className="text-red-500">*</span>
              </label>
              <select
                value={metadata.board}
                onChange={set("board")}
                required
                className="w-full text-sm border border-gray-300 rounded px-3 py-2"
              >
                <option value="">Select board</option>
                {EXAM_BOARDS.map((b) => <option key={b} value={b}>{b}</option>)}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Subject <span className="text-red-500">*</span>
              </label>
              <input
                value={metadata.subject}
                onChange={set("subject")}
                required
                placeholder="e.g. Economics"
                className="w-full text-sm border border-gray-300 rounded px-3 py-2"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Qualification level <span className="text-red-500">*</span>
              </label>
              <select
                value={metadata.qualification_level}
                onChange={set("qualification_level")}
                required
                className="w-full text-sm border border-gray-300 rounded px-3 py-2"
              >
                <option value="">Select level</option>
                {QUALIFICATION_LEVELS.map((l) => <option key={l} value={l}>{l.replace("_", " ")}</option>)}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Document type</label>
              <select
                value={metadata.document_type}
                onChange={set("document_type")}
                className="w-full text-sm border border-gray-300 rounded px-3 py-2"
              >
                {DOCUMENT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Year</label>
              <input
                type="number"
                value={metadata.year}
                onChange={set("year")}
                placeholder="e.g. 2023"
                min="1990"
                max="2099"
                className="w-full text-sm border border-gray-300 rounded px-3 py-2"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Session</label>
              <select
                value={metadata.session}
                onChange={set("session")}
                className="w-full text-sm border border-gray-300 rounded px-3 py-2"
              >
                <option value="">Select session</option>
                {SESSIONS.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>

            <div className="col-span-2">
              <label className="block text-sm font-medium text-gray-700 mb-1">Component</label>
              <input
                value={metadata.component}
                onChange={set("component")}
                placeholder="e.g. Paper 1, Unit 3"
                className="w-full text-sm border border-gray-300 rounded px-3 py-2"
              />
            </div>
          </div>

          {/* Progress bar */}
          {progress !== null && (
            <div>
              <div className="flex justify-between text-xs text-gray-500 mb-1">
                <span>{progress < 100 ? "Uploading..." : "Complete"}</span>
                <span>{progress}%</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div
                  className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                  style={{ width: `${progress}%` }}
                  role="progressbar"
                  aria-valuenow={progress}
                  aria-valuemin={0}
                  aria-valuemax={100}
                />
              </div>
            </div>
          )}

          {/* Error */}
          {error && (
            <div role="alert" className="bg-red-50 border border-red-200 rounded p-3 text-red-700 text-sm">
              {error}
            </div>
          )}

          {/* Success */}
          {result && (
            <div role="status" className="bg-green-50 border border-green-200 rounded p-3 text-sm">
              <p className="font-medium text-green-800">Upload successful</p>
              <p className="text-green-700 mt-1">{result.message}</p>
              <p className="text-green-600 text-xs mt-1">
                Resource #{result.resource_id} · Extraction: {result.extraction_status}
              </p>
            </div>
          )}

          <button
            type="submit"
            disabled={uploading || !file}
            className="w-full bg-blue-600 text-white py-2 rounded hover:bg-blue-700 disabled:opacity-50 font-medium text-sm"
          >
            {uploading ? "Uploading..." : "Upload to private corpus"}
          </button>
        </form>
      </div>
    </section>
  );
}
