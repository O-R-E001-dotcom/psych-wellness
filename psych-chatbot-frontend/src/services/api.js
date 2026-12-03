import { supabase } from "./supabaseClient";

const API_URL = import.meta.env.VITE_BACKEND_URL;

async function authHeader() {
  const { data } = await supabase.auth.getSession();
  const token = data?.session?.access_token;
  if (!token) throw new Error("Not authenticated");
  return { Authorization: `Bearer ${token}` };
}

/** Thin authenticated JSON client shared by the newer feature panels. */
export async function apiFetch(path, options = {}) {
  if (!API_URL) throw new Error("Backend URL is not configured");
  const headers = {
    "Content-Type": "application/json",
    ...(await authHeader()),
    ...(options.headers || {}),
  };
  const response = await fetch(`${API_URL}${path}`, { ...options, headers });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload?.detail || `Request failed (${response.status})`);
  }
  return payload;
}

export { API_URL };
