import { useMemo } from "react";
import axios, { AxiosInstance } from "axios";
import { useAuth } from "@clerk/react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { LANG, LOCALE, tx } from "@/lib/i18n";
export const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export function useApi(): AxiosInstance {
  const { getToken } = useAuth();
  return useMemo(() => {
    const inst = axios.create({ baseURL: API });
    inst.interceptors.request.use(async (cfg) => {
      const t = await getToken();
      if (t) cfg.headers.Authorization = `Bearer ${t}`;
      cfg.headers["X-Lang"] = LANG;
      return cfg;
    });
    return inst;
  }, [getToken]);
}

export function errText(e: any): string {
  const d = e?.response?.data?.detail;
  if (typeof d === "string") return tx(d);
  if (d?.message) return tx(d.message);
  if (Array.isArray(d)) return d.map((x: any) => x.msg).join("; ");
  return e?.message || tx("Что-то пошло не так");
}

export function useGet<T = any>(key: any[], url: string, opts: { refetchInterval?: number | false; enabled?: boolean } = {}) {
  const api = useApi();
  return useQuery<T>({ queryKey: key, queryFn: async () => (await api.get(url)).data, staleTime: 5_000, ...opts });
}

export function useSend(invalidate: any[][] = []) {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ method = "post", url, data }: { method?: "post" | "put" | "patch" | "delete"; url: string; data?: any }) =>
      (await api.request({ method, url, data })).data,
    onSuccess: () => invalidate.forEach((k) => qc.invalidateQueries({ queryKey: k })),
  });
}

export const fmtDateTime = (s?: string | null) => {
  if (!s) return "—";
  const d = new Date(s);
  return d.toLocaleString(LOCALE, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
};
export const fmtTime = (s?: string | null) => (s ? new Date(s).toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" }) : "");
export const localDT = (s: string) => s.replace("T", " ");
export const todayISO = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
export const ruDate = (iso: string) => new Date(`${iso}T12:00`).toLocaleDateString(LOCALE, { weekday: "short", day: "numeric", month: "long" });
