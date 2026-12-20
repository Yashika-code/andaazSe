import type {
  PresignUploadRequest,
  PresignUploadResponse,
  ProcessRecipeResponse,
  Recipe,
  RecipeSummary,
} from "@/types/recipe";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api";

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const errorBody = (await response.json()) as { detail?: string };
      if (errorBody.detail) {
        detail = errorBody.detail;
      }
    } catch {
      // Ignore JSON parse errors on non-JSON error responses
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export async function checkHealth(): Promise<{ status: string; service: string }> {
  const response = await fetch(`${API_BASE_URL}/health`);
  return handleResponse(response);
}

export async function requestPresignedUpload(
  payload: PresignUploadRequest
): Promise<PresignUploadResponse> {
  const response = await fetch(`${API_BASE_URL}/uploads/presign`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse(response);
}

export function uploadVideoToS3(
  uploadUrl: string,
  file: File,
  onProgress?: (percent: number) => void
): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", uploadUrl, true);
    xhr.setRequestHeader("Content-Type", file.type);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        const percent = Math.round((event.loaded / event.total) * 100);
        onProgress(percent);
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve();
      } else {
        reject(new Error(`S3 upload failed with status ${xhr.status}`));
      }
    };

    xhr.onerror = () => {
      reject(new Error("Network error while uploading video to S3."));
    };

    xhr.send(file);
  });
}

export async function triggerRecipeProcessing(
  recipeId: string
): Promise<ProcessRecipeResponse> {
  const response = await fetch(`${API_BASE_URL}/recipes/${recipeId}/process`, {
    method: "POST",
  });
  return handleResponse(response);
}

export async function getRecipe(recipeId: string): Promise<Recipe> {
  const response = await fetch(`${API_BASE_URL}/recipes/${recipeId}`);
  return handleResponse(response);
}

export async function listRecipes(): Promise<{ recipes: RecipeSummary[] }> {
  const response = await fetch(`${API_BASE_URL}/recipes`);
  return handleResponse(response);
}


export async function createRecipeFromURL(
  url: string
): Promise<ProcessRecipeResponse> {
  const response = await fetch(`${API_BASE_URL}/recipes/from-url`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ url }),
  });

  return handleResponse(response);
}
