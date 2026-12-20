
import { VideoUploader } from "@/components/VideoUploader";
import { VideoURLForm } from "@/components/VideoURLForm";

export default function UploadPage() {
  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-10 space-y-8 animate-fade-in">
      <div className="space-y-2">
        <h1 className="font-serif text-3xl font-bold text-[#3B2314]">
          Create Your Recipe
        </h1>

        <p className="text-sm text-[#6E4E37]">
          Upload a cooking video or paste a direct MP4 video link.
          Our AI will turn traditional cooking into an easy-to-follow recipe.
        </p>
      </div>

      <VideoUploader />

      <div className="flex items-center gap-4">
        <div className="h-px flex-1 bg-[#E8D9C5]" />
        <span className="text-xs font-medium text-[#8B735F]">
          OR
        </span>
        <div className="h-px flex-1 bg-[#E8D9C5]" />
      </div>

      <VideoURLForm />
    </div>
  );
}
