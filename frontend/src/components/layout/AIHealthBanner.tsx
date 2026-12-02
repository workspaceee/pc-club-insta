import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { Btn, EXPO } from "@/components/corbel/ui";
import { errText, useApi, useGet } from "@/lib/api";

import { tx } from "@/lib/i18n";
type Health = { ok: boolean; kind: string; message: string; at?: string };
const TITLE: Record<string, string> = {
  budget: tx("AI не отвечает клиентам — закончился баланс"),
  auth: tx("AI не отвечает клиентам — ключ не принят"),
  rate: tx("AI временно перегружен"),
  model: tx("AI не отвечает — модель недоступна"),
  network: tx("Нет связи с AI"),
};

/** Global, plain-language notice when the AI provider fails. Clients' chats go to managers meanwhile. */
export function AIHealthBanner({ admin }: { admin: boolean }) {
  const q = useGet<Health>(["ai-health"], "/settings/ai/health", { refetchInterval: 30000 });
  const api = useApi();
  const nav = useNavigate();
  const [busy, setBusy] = useState(false);
  const h = q.data;
  const show = !!h && h.ok === false;
  const retry = async () => {
    setBusy(true);
    try {
      const r = (await api.post("/settings/ai/test")).data;
      r.ok ? toast.success(tx("AI снова на связи")) : toast.error(r.error || tx("AI пока недоступен"));
      q.refetch();
    } catch (e) { toast.error(errText(e)); } finally { setBusy(false); }
  };
  return (
    <AnimatePresence initial={false}>
      {show && (
        <motion.div role="alert" data-testid="ai-health-banner" initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.24, ease: EXPO }}
          className="mb-3 flex flex-wrap items-center justify-between gap-3 rounded-[18px] bg-[var(--cb-down-soft)] px-4 py-3 shadow-[inset_0_0_0_1px_var(--cb-line)]">
          <div className="flex min-w-0 items-start gap-2.5">
            <AlertTriangle size={16} className="mt-0.5 flex-none text-[var(--cb-down)]" aria-hidden="true" />
            <div className="min-w-0">
              <b className="text-[13.5px] font-semibold" data-testid="ai-health-title">{TITLE[h!.kind] || tx("AI временно не отвечает")}</b>
              <p className="cb-muted text-[12.5px] leading-snug" data-testid="ai-health-message">{tx("{0} Пока это так, новые диалоги передаются менеджеру.", [h!.message])}</p>
            </div>
          </div>
          {admin && (
            <div className="flex flex-none gap-2">
              <Btn size="sm" variant="ghost" onClick={() => nav("/settings/ai")} testId="ai-health-settings">{tx("Настройки модели")}</Btn>
              <Btn size="sm" variant="glass" loading={busy} onClick={retry} testId="ai-health-retry"><RefreshCw size={13} />{tx("Проверить снова")}</Btn>
            </div>
          )}
        </motion.div>
      )}
    </AnimatePresence>
  );
}
