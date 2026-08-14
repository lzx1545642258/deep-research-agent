import axios, { AxiosError } from "axios";

/** 后端错误响应统一格式 { detail: string } */
export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export const API_BASE: string = import.meta.env.VITE_API_BASE || "/api";

export const http = axios.create({
  baseURL: API_BASE,
  timeout: 300_000, // Agent 任务可能长时间执行，放宽超时
});

// 统一把后端 { detail } 错误格式化为 ApiError，便于调用方提示
http.interceptors.response.use(
  (resp) => resp,
  (error: AxiosError<{ detail?: string }>) => {
    const status = error.response?.status ?? 0;
    const detail =
      error.response?.data?.detail ??
      (status === 0 ? "无法连接后端服务" : `请求失败 (${status})`);
    return Promise.reject(new ApiError(status, detail));
  }
);
