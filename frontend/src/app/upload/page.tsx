import { VideoUploader } from "@/components/VideoUploader";

export default function UploadPage() {
  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-10 space-y-6 animate-fade-in">
      <div className="space-y-2">
        <h1 className="font-serif text-3xl font-bold text-[#3B2314]">
          Upload Cooking Video
        </h1>
        <p className="text-sm text-[#6E4E37]">
          Upload a video of traditional home cooking. Your video is validated
          locally and uploaded directly to Amazon S3 via a presigned URL.
        </p>
      </div>

      <VideoUploader />
    </div>
  );
}

