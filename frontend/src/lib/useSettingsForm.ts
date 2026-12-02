import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { errText, useApi, useGet } from "@/lib/api";
import { useQueryClient } from "@tanstack/react-query";

import { tx } from "@/lib/i18n";
/** Load a settings document, edit it locally, save with PUT and a clear status. */
export function useSettingsForm<T extends Record<string, any>>(url: string, key: string) {
  const q = useGet<T>([key], url);
  const api = useApi();
  const qc = useQueryClient();
  const [form, setForm] = useState<T | null>(null);
  const [saving, setSaving] = useState(false);
  const [savedAt, setSavedAt] = useState<number | null>(null);
  useEffect(() => { if (q.data && !form) setForm(structuredClone(q.data)); }, [q.data, form]);
  const dirty = useMemo(() => !!form && !!q.data && JSON.stringify(form) !== JSON.stringify(q.data), [form, q.data]);
  const set = (patch: Partial<T>) => setForm((f) => ({ ...(f as T), ...patch }));
  const save = async (transform?: (f: T) => any) => {
    if (!form) return;
    setSaving(true);
    try {
      const res = (await api.put(url, transform ? transform(form) : form)).data;
      qc.setQueryData([key], res);
      setForm(structuredClone(res));
      setSavedAt(Date.now());
      toast.success(tx("Настройки сохранены — AI использует их со следующего сообщения"));
    } catch (e) {
      toast.error(errText(e));
    } finally {
      setSaving(false);
    }
  };
  const reset = () => q.data && setForm(structuredClone(q.data));
  return { form, set, setForm, save, reset, dirty, saving, savedAt, loading: q.isLoading, error: q.error };
}
