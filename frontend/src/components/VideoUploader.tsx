"use client";

import { useState, useRef, type DragEvent, type ChangeEvent } from "react";
import {
  requestPresignedUpload,
  triggerRecipeProcessing,
  uploadVideoToS3,
} from "@/lib/api";

const ALLOWED_TYPES = [
  "video/mp4",
  "video/quicktime",
  "video/webm",
  "video/x-msvideo",
];
const MAX_SIZE_MB = 200;
const MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024;

export function VideoUploader() {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const validateAndSelectFile = (selected: File) => {
    setError(null);
    setStatusMessage(null);
    setUploadProgress(0);

    if (!ALLOWED_TYPES.includes(selected.type)) {
      setError(
        `Unsupported format (${selected.type || "unknown"}). Please upload MP4, MOV, WebM, or AVI.`
      );
      return;
    }

    if (selected.size > MAX_SIZE_BYTES) {
      setError(
        `File is too large (${(selected.size / (1024 * 1024)).toFixed(1)} MB). Maximum allowed size is ${MAX_SIZE_MB} MB.`
      );
      return;
    }

    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }

    setFile(selected);
    setPreviewUrl(URL.createObjectURL(selected));
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) validateAndSelectFile(dropped);
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0];
    if (selected) validateAndSelectFile(selected);
  };

  const handleUpload = async () => {
    if (!file) return;
    setIsUploading(true);
    setError(null);
    setStatusMessage("Requesting secure S3 upload URL...");

    try {
      const presign = await requestPresignedUpload({
        filename: file.name,
        content_type: file.type,
      });

      setStatusMessage("Uploading video directly to Amazon S3...");
      await uploadVideoToS3(presign.upload_url, file, (pct) => {
        setUploadProgress(pct);
      });

      setStatusMessage("Starting AI recipe extraction pipeline...");
      await triggerRecipeProcessing(presign.recipe_id);

      setStatusMessage(
        `Upload complete! Recipe ID: ${presign.recipe_id}. You can track progress on the Dashboard.`
      );
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Upload failed unexpectedly.";
      setError(
        `${message} (Note: Backend API is not yet implemented in this frontend-only phase.)`
      );
      setStatusMessage(null);
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={`cursor-pointer rounded-2xl border-2 border-dashed p-10 text-center transition-all ${
          isDragging
            ? "border-[#D96B27] bg-[#F6EDE1]"
            : "border-[#E8D9C5] bg-white hover:border-[#D96B27]/60 hover:bg-[#FDF8F2]"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={ALLOWED_TYPES.join(",")}
          onChange={handleFileChange}
          className="hidden"
        />
        <div className="mx-auto w-14 h-14 rounded-2xl bg-[#F6EDE1] text-[#D96B27] flex items-center justify-center text-2xl font-bold mb-4">
          ↑
        </div>
        <p className="font-serif text-lg font-semibold text-[#3B2314]">
          Drag & drop your cooking video here
        </p>
        <p className="text-sm text-[#6E4E37] mt-1">
          or click to browse • MP4, MOV, WebM, AVI up to {MAX_SIZE_MB} MB
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {file && previewUrl && (
        <div className="rounded-2xl border border-[#E8D9C5] bg-white p-6 shadow-sm space-y-4 animate-fade-in">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-semibold text-[#3B2314]">{file.name}</p>
              <p className="text-xs text-[#6E4E37]">
                {(file.size / (1024 * 1024)).toFixed(2)} MB &bull; {file.type}
              </p>
            </div>
            <button
              type="button"
              onClick={handleUpload}
              disabled={isUploading}
              className="px-5 py-2.5 rounded-xl bg-[#D96B27] text-white text-sm font-semibold hover:bg-[#B85316] disabled:opacity-50 transition-colors"
            >
              {isUploading ? "Uploading..." : "Upload & Extract Recipe"}
            </button>
          </div>

          <video
            src={previewUrl}
            controls
            className="w-full rounded-xl border border-[#E8D9C5] max-h-80 bg-black"
          />

          {(isUploading || uploadProgress > 0) && (
            <div className="space-y-1.5">
              <div className="flex justify-between text-xs font-medium text-[#6E4E37]">
                <span>Upload Progress</span>
                <span>{uploadProgress}%</span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-[#F6EDE1] overflow-hidden">
                <div
                  className="h-full bg-[#D96B27] transition-all duration-200"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>
            </div>
          )}

          {statusMessage && (
            <p className="text-sm text-[#3B2314] bg-[#F6EDE1] rounded-xl px-4 py-2.5">
              {statusMessage}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

