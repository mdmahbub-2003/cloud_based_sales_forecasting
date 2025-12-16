/* src/lib/api.js
   Exports API_BASE_URL and helpers used by the app.
   Uses Vite env var VITE_BACKEND_URL (set .env.local or in Vercel).
*/
export const API_BASE_URL = import.meta.env.VITE_BACKEND_URL || "";

/** POST file (CSV) to /predict endpoint */
export async function postPredict(file, periods = 30) {
  const url = `${API_BASE_URL}/predict`;
  const fd = new FormData();
  fd.append("periods", String(periods));
  fd.append("file", file);

  const res = await fetch(url, {
    method: "POST",
    body: fd
  });

  if (!res.ok) {
    const txt = await res.text();
    throw new Error(`API error ${res.status}: ${txt}`);
  }
  return res.json();
}

/** simple health check caller */
export async function health() {
  if (!API_BASE_URL) return null;
  const url = `${API_BASE_URL}/health`;
  const res = await fetch(url);
  if (!res.ok) return null;
  return res.json();
}
