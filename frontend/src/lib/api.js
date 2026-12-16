import axios from "axios";

// Same-origin by default (FastAPI serves the build, Vite proxies in dev).
// Set VITE_API_URL only when the frontend is hosted separately (e.g. Vercel + Render).
const api = axios.create({ baseURL: `${import.meta.env.VITE_API_URL || ""}/api`, timeout: 60000 });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("tl_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401 && localStorage.getItem("tl_token")) {
      localStorage.removeItem("tl_token");
      localStorage.removeItem("tl_user");
      window.dispatchEvent(new Event("tl-logout"));
    }
    return Promise.reject(err);
  }
);

export const imageUrl = (id) => `${import.meta.env.VITE_API_URL || ""}/api/investigations/${id}/image`;

export function errorMessage(err) {
  const d = err?.response?.data?.detail;
  if (Array.isArray(d)) return d.map((x) => `${x.loc?.slice(-1)[0]}: ${x.msg}`).join("; ");
  return d || err?.message || "Something went wrong";
}

export default api;
