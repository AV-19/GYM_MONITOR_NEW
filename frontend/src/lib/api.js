import axios from "axios";

export const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

// Ingress returns Access-Control-Allow-Origin: * so credentialed requests are rejected by browsers.
// Auth therefore travels as a Bearer token (backend also accepts httpOnly cookies for API clients).
export const api = axios.create({ baseURL: API });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("gm_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export function errMsg(detail) {
  if (detail == null) return "Something went wrong. Please try again.";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail))
    return detail.map((e) => (e && typeof e.msg === "string" ? e.msg : JSON.stringify(e))).join(" ");
  if (detail && typeof detail.msg === "string") return detail.msg;
  return String(detail);
}

export const apiError = (e) => errMsg(e?.response?.data?.detail) || e.message;

export const inr = (n) =>
  `₹${Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

export const fileUrl = (u) =>
  !u ? null : u.startsWith("http") ? u : `${process.env.REACT_APP_BACKEND_URL}${u}`;

export const fmtDate = (d) =>
  d ? new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "-";

export async function uploadImage(file) {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post("/upload", form);
  return data.url;
}
