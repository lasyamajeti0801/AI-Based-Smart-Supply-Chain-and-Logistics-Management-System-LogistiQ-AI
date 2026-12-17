import axios, { type InternalAxiosRequestConfig } from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "/api";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem("logistiq_access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

interface RetryableRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config as RetryableRequestConfig | undefined;
    if (error.response?.status === 401 && originalRequest && !originalRequest._retry) {
      const refreshToken = localStorage.getItem("logistiq_refresh_token");
      if (refreshToken) {
        originalRequest._retry = true;
        try {
          const { data } = await axios.post<{ access: string; refresh?: string }>(
            `${API_BASE_URL}/auth/token/refresh/`,
            { refresh: refreshToken },
          );
          localStorage.setItem("logistiq_access_token", data.access);
          if (data.refresh) {
            localStorage.setItem("logistiq_refresh_token", data.refresh);
          }
          originalRequest.headers.Authorization = `Bearer ${data.access}`;
          return apiClient(originalRequest);
        } catch {
          localStorage.removeItem("logistiq_access_token");
          localStorage.removeItem("logistiq_refresh_token");
        }
      }
    }
    return Promise.reject(error);
  },
);

export interface HealthResponse {
  status: string;
  service: string;
  database: string;
}

export async function fetchSystemHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/health/");
  return data;
}
