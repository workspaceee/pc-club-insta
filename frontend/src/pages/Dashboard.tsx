import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Activity, ArrowRight, BellRing, Bot, CalendarClock, Gauge, Instagram, MessageSquare, Send, TriangleAlert } from "lucide-react";
import { BOOKING_STATUS, CONV_STATUS, Chip, Count, EXPO, Empty, Loading, Pane, PaneHead, Tile } from "@/components/corbel/ui";
import { fmtDateTime, localDT, useGet } from "@/lib/api";

import { LOCALE, tx } from "@/lib/i18n";
const fmtClub = (s: string) => (s ? `${new Date(`${s.slice(0, 10)}T12:00`).toLocaleDateString(LOCALE, { day: "2-digit", month: "short" })}, ${s.slice(11, 16)}` : "—");
export default function Dashboard() {
  const nav = useNavigate();
  const q = useGet<any>(["dashboard"], "/dashboard", { refetchInterval: 20000 });
  if (q.isLoading || !q.data) return <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map((i) => <span key={i} className="cb-skel h-[104px] !rounded-[20px]" />)}</div>;
  const d = q.data;
  const max = Math.max(1, ...d.days.map((x: any) => x.auto + x.handoff));
  return (
    <div className="grid gap-3" data-testid="dashboard">
      {d.business_is_sample && (
        <Pane className="flex flex-wrap items-center justify-between gap-3 !py-3.5">
          <span className="flex items-center gap-2 text-[13.5px]"><TriangleAlert size={16} className="text-[var(--cb-warn)]" />{tx("Сейчас в панели демо-данные клуба. Замените их своими — AI отвечает только по ним.")}</span>
          <button className="cb-btn cb-btn-sm cb-btn-ink" onClick={() => nav("/settings/business")} data-testid="fill-business-btn">{tx("Заполнить данные")}</button>
        </Pane>
      )}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Tile tone="sky" testId="kpi-inbound"><p className="cb-muted text-[13px] font-semibold">{tx("Сообщений сегодня")}</p><Count value={d.kpi.inbound_today} className="mt-1 block text-[28px] font-semibold leading-tight tracking-[-0.03em]" /><p className="cb-muted text-[12.5px]">{tx("всего диалогов: {0}", [d.kpi.conversations])}</p></Tile>
        <Tile tone="mint" delay={0.05} testId="kpi-auto"><p className="cb-muted text-[13px] font-semibold">{tx("AI справился сам")}</p><Count value={d.kpi.automation_rate} format={(n) => `${Math.round(n)}%`} className="mt-1 block text-[28px] font-semibold leading-tight tracking-[-0.03em]" /><p className="cb-muted text-[12.5px]">{tx("{0} ответов · {1} передач", [d.kpi.auto_today, d.kpi.handoff_today])}</p></Tile>
        <Tile tone="lemon" delay={0.1} testId="kpi-bookings"><p className="cb-muted text-[13px] font-semibold">{tx("Брони на сегодня")}</p><Count value={d.kpi.bookings_today} className="mt-1 block text-[28px] font-semibold leading-tight tracking-[-0.03em]" /><p className="cb-muted text-[12.5px]">{tx("мест занято: {0}", [d.kpi.seats_today])}</p></Tile>
        <Tile tone="coral" delay={0.15} testId="kpi-waiting"><p className="cb-muted text-[13px] font-semibold">{tx("Ждут менеджера")}</p><Count value={d.kpi.waiting} className="mt-1 block text-[28px] font-semibold leading-tight tracking-[-0.03em]" /><p className="cb-muted text-[12.5px]">{tx("в работе у менеджера: {0}", [d.kpi.human_active])}</p></Tile>
      </div>

      <div className="grid gap-3 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <Pane delay={0.1} testId="activity-chart">
          <PaneHead icon={<Activity />} title={tx("Работа AI за 7 дней")} hint={tx("Автоматические ответы и передачи менеджеру")} right={<><Chip tone="ink" dot>AI</Chip><Chip tone="down" dot>{tx("Менеджер")}</Chip></>} />
          <div className="flex h-[150px] items-end gap-3">
            {d.days.map((x: any, i: number) => {
              const h = ((x.auto + x.handoff) / max) * 100;
              return (
                <div key={x.date} className="flex h-full min-w-0 flex-1 flex-col items-center justify-end gap-2">
                  <span className="cb-muted text-[11.5px] font-bold">{x.auto + x.handoff || ""}</span>
                  <motion.div className="flex w-full max-w-[56px] flex-col justify-end overflow-hidden rounded-[12px] bg-[var(--cb-well)]" style={{ height: "100%" }}>
                    <motion.div className="flex w-full flex-col justify-end" initial={{ height: 0 }} animate={{ height: `${Math.max(h, 2)}%` }} transition={{ duration: 1, ease: EXPO, delay: i * 0.05 }}>
                      <div className="bg-[var(--cb-down)]" style={{ flex: x.handoff || 0.0001 }} />
                      <div className="cb-lens" style={{ flex: x.auto || 0.0001 }} />
                    </motion.div>
                  </motion.div>
                  <span className="cb-faint text-[11.5px] font-semibold">{new Date(x.date).toLocaleDateString(LOCALE, { weekday: "short" })}</span>
                </div>
              );
            })}
          </div>
        </Pane>
        <Pane delay={0.15} testId="occupancy">
          <PaneHead icon={<Gauge />} title={tx("Занято прямо сейчас")} hint={tx("Время клуба: {0}", [fmtClub(d.now_local)])} right={<button className="cb-btn cb-btn-sm cb-btn-ghost" onClick={() => nav("/bookings")} data-testid="open-floor-plan">{tx("Планировщик зала")} <ArrowRight size={14} /></button>} />
          <div className="grid gap-3.5">
            {d.occupancy.map((c: any, i: number) => (
              <div key={c.id}>
                <div className="mb-1.5 flex justify-between text-[13px]"><b className="font-semibold">{c.name}</b><span className="cb-muted">{c.used} / {c.capacity}</span></div>
                <div className="h-2.5 overflow-hidden rounded-full bg-[var(--cb-well)]"><motion.div className="cb-lens h-full rounded-full" initial={{ width: 0 }} animate={{ width: `${c.capacity ? (c.used / c.capacity) * 100 : 0}%` }} transition={{ duration: 1, ease: EXPO, delay: i * 0.06 }} /></div>
              </div>
            ))}
          </div>
        </Pane>
      </div>

      <div className="grid gap-3 xl:grid-cols-3">
        <Pane delay={0.2} className="xl:col-span-1" testId="attention-list">
          <PaneHead icon={<BellRing />} title={tx("Нужно внимание")} right={<button className="cb-btn cb-btn-sm cb-btn-ghost" onClick={() => nav("/conversations")}>{tx("Все")} <ArrowRight size={14} /></button>} />
          {d.attention.length === 0 ? <Empty icon={<Bot size={20} />} title={tx("Все диалоги ведёт AI")} hint={tx("Когда понадобится человек, диалог появится здесь.")} /> : (
            <ul className="grid gap-1">
              {d.attention.map((c: any) => (
                <li key={c.id}><button className="cb-row grid w-full gap-1 rounded-[14px] px-3 py-2 text-left" onClick={() => nav(`/conversations/${c.id}`)} data-testid={`attention-${c.id}`}>
                  <span className="flex items-center justify-between gap-2"><b className="truncate text-[13.5px]">{c.customer?.username ? `@${c.customer.username}` : c.customer?.name || tx("Клиент")}</b><Chip tone={CONV_STATUS[c.status]?.tone}>{CONV_STATUS[c.status]?.label}</Chip></span>
                  <span className="cb-muted truncate text-[12.5px]">{c.handoff?.reason || c.last_text}</span>
                </button></li>
              ))}
            </ul>
          )}
        </Pane>
        <Pane delay={0.25} testId="upcoming-bookings">
          <PaneHead icon={<CalendarClock />} title={tx("Ближайшие брони")} right={<button className="cb-btn cb-btn-sm cb-btn-ghost" onClick={() => nav("/bookings")}>{tx("Все")} <ArrowRight size={14} /></button>} />
          {d.upcoming.length === 0 ? <Empty icon={<CalendarClock size={20} />} title={tx("Нет предстоящих броней")} /> : (
            <ul className="grid gap-1">{d.upcoming.map((b: any) => (
              <li key={b.id}><button className="cb-row flex w-full items-center justify-between gap-2 rounded-[14px] px-3 py-2 text-left" onClick={() => nav("/bookings")} data-testid={`upcoming-${b.id}`}>
                <span className="min-w-0"><b className="block truncate text-[13.5px]">{b.category_name} × {b.quantity}</b><span className="cb-muted text-[12.5px]">{localDT(b.start_local)}–{b.end_local.slice(11)}</span></span>
                <Chip tone={BOOKING_STATUS[b.status]?.tone}>{BOOKING_STATUS[b.status]?.label}</Chip>
              </button></li>))}</ul>
          )}
        </Pane>
        <Tile tone="ocean" delay={0.3} testId="system-status">
          <p className="cb-eyebrow mb-3" style={{ color: "var(--cb-muted)" }}>{tx("Состояние системы")}</p>
          <h3 className="mb-3 text-[18px] font-semibold tracking-[-0.02em]">{d.manager_name} · {d.club_name || tx("клуб")}</h3>
          <ul className="grid gap-2.5 text-[13.5px]">
            <li className="flex items-center justify-between"><span className="flex items-center gap-2"><Bot size={16} />{tx("Автоответы")}</span><b>{d.integrations.auto_reply ? tx("включены") : tx("выключены")}</b></li>
            <li className="flex items-center justify-between"><span className="flex items-center gap-2"><MessageSquare size={16} />{tx("Модель")}</span><b className="truncate pl-2">{d.integrations.llm_model}</b></li>
            <li className="flex items-center justify-between"><span className="flex items-center gap-2"><Instagram size={16} />Instagram</span><b>{d.integrations.instagram ? `@${d.integrations.instagram_user}` : tx("не подключён")}</b></li>
            <li className="flex items-center justify-between"><span className="flex items-center gap-2"><Send size={16} />Telegram</span><b>{d.integrations.telegram ? tx("подключён") : tx("не подключён")}</b></li>
          </ul>
          <p className="cb-faint mt-4 text-[12px]">{tx("Обновлено {0}", [fmtDateTime(new Date().toISOString())])}</p>
        </Tile>
      </div>
    </div>
  );
}
