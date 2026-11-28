const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

const REQUEST_TIMEOUT_MS = 120000;

export class ApiError extends Error {
  constructor(message, status = 500, errorCode = "API_ERROR") {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errorCode = errorCode;
  }
}

async function parseErrorResponse(response) {
  try {
    const data = await response.json();
    if (data && typeof data === "object") {
      let detailMessage = null;
      if (typeof data.detail === "string") {
        detailMessage = data.detail;
      } else if (Array.isArray(data.detail) && data.detail.length > 0) {
        detailMessage = data.detail[0]?.msg || null;
      }
      const message =
        data.message ||
        detailMessage ||
        `Request failed with status ${response.status}.`;
      const errorCode = data.error_code || `HTTP_${response.status}`;
      return new ApiError(message, response.status, errorCode);
    }
  } catch {
    // Non-JSON response body
  }
  return new ApiError(
    `Request failed with status ${response.status}.`,
    response.status,
    `HTTP_${response.status}`
  );
}

async function fetchWithTimeout(url, options = {}, timeoutMs = REQUEST_TIMEOUT_MS) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    return await fetch(url, {
      ...options,
      signal: controller.signal,
    });
  } catch (err) {
    if (err?.name === "AbortError") {
      throw new ApiError(
        "Request timed out — if the server was waking up on Render free tier, please click Summarize again.",
        408,
        "REQUEST_TIMEOUT"
      );
    }
    throw new ApiError(
      "Cannot connect to the backend API server. Make sure FastAPI is running on port 8000.",
      0,
      "NETWORK_ERROR"
    );
  } finally {
    clearTimeout(timeoutId);
  }
}

async function request(path, options = {}) {
  const url = `${API_BASE_URL}${path}`;
  const response = await fetchWithTimeout(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
}

export function checkHealth() {
  return request("/api/health");
}

export function summarizeVideo({
  url = "",
  style = "short",
  language = "English",
  manual_transcript = "",
}) {
  const payload = {
    style,
    language,
  };
  if (url && url.trim()) {
    payload.url = url.trim();
  }
  if (manual_transcript && manual_transcript.trim()) {
    payload.manual_transcript = manual_transcript.trim();
  }

  return request("/api/summarize", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getHistory(query = "") {
  const trimmed = query.trim();
  const suffix = trimmed ? `?q=${encodeURIComponent(trimmed)}` : "";
  return request(`/api/history${suffix}`);
}

export function getSummary(id) {
  return request(`/api/summaries/${encodeURIComponent(id)}`);
}

export function deleteSummary(id) {
  return request(`/api/summaries/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

export function getChatMessages(id) {
  return request(`/api/summaries/${encodeURIComponent(id)}/chat`);
}

export function askQuestion(id, question) {
  return request(`/api/summaries/${encodeURIComponent(id)}/ask`, {
    method: "POST",
    body: JSON.stringify({ question }),
  });
}

export function getExportUrl(id, format = "txt") {
  return `${API_BASE_URL}/api/summaries/${encodeURIComponent(id)}/export?format=${encodeURIComponent(format)}`;
}

export async function downloadExport(id, format = "txt", fallbackName = "summary") {
  const url = getExportUrl(id, format);
  const response = await fetchWithTimeout(url);

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : `${fallbackName}.${format}`;

  const blob = await response.blob();
  const objectUrl = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(objectUrl);
}
