import axios from "axios";

const api = axios.create({ baseURL: "/api/v1" });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let refreshing = null;

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    if (error.response?.status !== 401 || original._retry || original.url?.includes("/auth/login")) {
      return Promise.reject(error);
    }
    original._retry = true;
    const refresh = localStorage.getItem("refresh_token");
    if (!refresh) return Promise.reject(error);
    refreshing = refreshing || axios.post("/api/v1/auth/refresh", { refresh_token: refresh });
    try {
      const { data } = await refreshing;
      localStorage.setItem("access_token", data.access_token);
      localStorage.setItem("refresh_token", data.refresh_token);
      localStorage.setItem("user", JSON.stringify(data.user));
      original.headers.Authorization = `Bearer ${data.access_token}`;
      return api(original);
    } catch (refreshError) {
      localStorage.clear();
      window.location.href = "/login";
      return Promise.reject(refreshError);
    } finally {
      refreshing = null;
    }
  }
);

export default api;
