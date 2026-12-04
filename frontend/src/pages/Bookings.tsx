import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Bell, CalendarClock, CalendarDays, CalendarPlus, CalendarX2, Check, CheckCheck, ChevronLeft, ChevronRight, Clock, Flame, Instagram, Pencil, ReceiptText, Search, UserRound, Wallet, X } from "lucide-react";
import { BOOKING_STATUS, bookingState, Btn, Chip, Empty, Field, Group, Loading, Pane, PaneHead, PillTabs, Sheet, Stat, Stagger, StaggerItem, Switch, TimeField, confirmDialog } from "@/components/corbel/ui";
import { useMoney } from "@/lib/money";
import FloorPlan from "@/components/bookings/FloorPlan";
import { API, errText, fmtDateTime, ruDate, todayISO, useApi, useGet, useSend } from "@/lib/api";

import { LOCALE, tx } from "@/lib/i18n";
const shift = (iso: string, d: number) => { const x = new Date(`${iso}T12:00`); x.setDate(x.getDate() + d); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`; };
const DURS = [60, 120, 180, 300];
const ruNum = (iso: string) => (iso ? `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}` : "—");
const ruShort = (iso: string) => new Date(`${iso}T12:00`).toLocaleDateString(LOCALE, { weekday: "short", day: "numeric", month: "short" });

/* Date shown as ДД.ММ.ГГГГ regardless of browser language; the native picker still opens on click. */
function DateField({ value, onChange, testId, className = "" }: { value: string; onChange: (v: string) => void; testId: string; className?: string }) {
  return (
    <label className={`cb-input relative flex cursor-pointer items-center gap-2 ${className}`}>
      <CalendarDays size={14} className="cb-faint flex-none" />
      <span className="tabular-nums" data-testid={`${testId}-text`}>{ruNum(value)}</span>
      <input type="date" lang="ru" value={value} onChange={(e) => e.target.value && onChange(e.target.value)} data-testid={testId}
        onClick={(e) => { try { (e.currentTarget as any).showPicker?.(); } catch { /* older browsers open on their own */ } }}
        className="absolute inset-0 h-full w-full cursor-pointer opacity-0" aria-label={tx("Дата")} />
    </label>
  );
}
const durLabel = (m: number) => (m % 60 ? tx("{0} ч {1} мин", [Math.floor(m / 60), m % 60]) : tx("{0} ч", [m / 60]));
const who = (b: any) => { const n = b.customer?.name, u = b.customer?.username; return n && u ? `${n} · @${u}` : n || (u ? `@${u}` : tx("Без имени")); };
const INVALIDATE = [["bookings"], ["day-load"], ["dashboard"], ["floor"]];

/* ── create / edit sheet ───────────────────────────────────────── */
function BookingSheet({ booking, onClose, cats, date, clubNow }: { booking: any | null; onClose: () => void; cats: any[]; date: string; clubNow: string }) {
  const { fmt: money } = useMoney();
  const api = useApi();
  const nav = useNavigate();
  const send = useSend(INVALIDATE);
  const edit = !!booking?.id;
  const [f, setF] = useState<any>(() => edit ? {
    category_id: booking.category_id, quantity: booking.quantity, date: booking.start_local.slice(0, 10), start_time: booking.start_local.slice(11, 16),
    duration_minutes: booking.duration_minutes, customer_name: booking.customer?.name || "", customer_contact: booking.customer?.contact || "",
    note: booking.note || "", status: booking.status, notify_client: !!booking.conversation_id,
  } : { category_id: cats[0]?.id || "", quantity: 1, date, start_time: clubNow && clubNow.slice(0, 10) === date && Number(clubNow.slice(11, 13)) >= 18 ? `${String(Math.min(23, Number(clubNow.slice(11, 13)) + 1)).padStart(2, "0")}:00` : "19:00", duration_minutes: 120, customer_name: "", customer_contact: "", note: "", status: "confirmed", notify_client: false });
  const [avail, setAvail] = useState<any>(null);
  const set = (p: any) => setF((x: any) => ({ ...x, ...p }));
  const cid = f.category_id || cats[0]?.id;
  const allCats = edit && !cats.find((c) => c.id === booking.category_id) ? [{ id: booking.category_id, name: booking.category_name, capacity: booking.quantity }, ...cats] : cats;

  // live availability for the chosen slot (the booking itself is excluded when editing)
  useEffect(() => {
    if (!cid || !f.date || !f.start_time || !f.duration_minutes) return;
    const t = setTimeout(async () => {
      try {
        setAvail((await api.get("/bookings/availability", { params: { category_id: cid, date: f.date, start_time: f.start_time, duration_minutes: Number(f.duration_minutes), quantity: Number(f.quantity) || 1, exclude_id: edit ? booking.id : "" } })).data);
      } catch { setAvail(null); }
    }, 350);
    return () => clearTimeout(t);
  }, [api, cid, f.date, f.start_time, f.duration_minutes, f.quantity, edit, booking?.id]);

  const enough = avail ? avail.free >= Number(f.quantity || 1) : true;
  const okSlot = enough && avail?.within_hours && !avail?.in_past;
  const payload = () => ({ ...f, category_id: cid, quantity: Number(f.quantity), duration_minutes: Number(f.duration_minutes) });
  const submit = async () => {
    try {
      if (edit) {
        const r = await send.mutateAsync({ method: "put", url: `/bookings/${booking.id}`, data: payload() });
        toast.success(r.changes?.length ? tx("Бронь обновлена") : tx("Изменений нет"));
        (r.warnings || []).forEach((w: string) => toast.warning(w));
        if (r.notified === "sent") toast.info(tx("Клиенту отправлено сообщение об изменении"));
        if (r.notified === "skipped_window") toast.warning(tx("Клиенту не написали: 24-часовое окно Instagram закрыто"));
      } else {
        const { notify_client, ...body } = payload();
        await send.mutateAsync({ url: "/bookings", data: body });
        toast.success(tx("Бронь создана"));
      }
      onClose();
    } catch (e: any) { const d = e?.response?.data?.detail; toast.error(errText(e) + (d?.available != null ? tx(" (свободно: {0})", [d.available]) : "")); }
  };
  const cancelBooking = async () => {
    if (!(await confirmDialog({ title: tx("Отменить бронь?"), text: tx("Места освободятся сразу. Запись останется в списке «Отменённые»."), ok: tx("Отменить бронь"), cancel: tx("Не отменять"), danger: true }))) return;
    try {
      const r = await send.mutateAsync({ method: "put", url: `/bookings/${booking.id}`, data: { ...payload(), status: "cancelled" } });
      toast.success(tx("Бронь отменена"));
      if (r.notified === "sent") toast.info(tx("Клиенту отправлено сообщение об отмене"));
      onClose();
    } catch (e) { toast.error(errText(e)); }
  };

  const footer = (
    <>
      {edit && ["pending", "confirmed"].includes(booking.status) && <Btn size="sm" variant="danger" onClick={cancelBooking} className="mr-auto" testId="booking-edit-cancel-button"><X size={14} />{tx("Отменить бронь")}</Btn>}
      <Btn size="sm" variant="ghost" onClick={onClose} testId="booking-edit-close">{tx("Закрыть")}</Btn>
      <Btn size="sm" variant="ink" onClick={submit} loading={send.isPending} testId={edit ? "booking-edit-save-button" : "nb-submit-btn"}>{edit ? tx("Сохранить") : tx("Создать бронь")}</Btn>
    </>
  );
  return (
    <Sheet open onClose={onClose} title={edit ? tx("Бронь") : tx("Новая бронь")} testId={edit ? "edit-booking-sheet" : "new-booking-sheet"} width={500} footer={footer}
      subtitle={edit ? <>{booking.source === "ai" ? tx("Создана AI") : tx("Создана вручную")} · {fmtDateTime(booking.created_at)}</> : tx("Места проверяются автоматически")}>
      {edit && (booking.late_eta || booking.reminder_state || booking.conversation_id) && (
        <div className="flex flex-wrap items-center gap-1.5" data-testid="booking-edit-meta">
          {booking.late_eta && <Chip tone="warn" dot>{tx("Опаздывает · будет {0}", [booking.late_eta.slice(11)])}</Chip>}
          {booking.reminder_state === "sent" && <Chip tone="up"><Bell size={11} />{tx("Напоминание отправлено")}</Chip>}
          {booking.reminder_state === "skipped_window" && <Chip>{tx("Напоминание: окно Instagram закрыто")}</Chip>}
          {booking.conversation_id && <button type="button" className="cb-quick" onClick={() => nav(`/conversations/${booking.conversation_id}`)} data-testid="booking-open-conversation"><Instagram size={12} className="mr-1" />{tx("Открыть диалог")}</button>}
        </div>
      )}
      <Group title={tx("Место")}>
        <Field label={tx("Категория")}><select className="cb-input cb-select" value={cid} onChange={(e) => set({ category_id: e.target.value })} data-testid="nb-category">{allCats.map((c) => <option key={c.id} value={c.id}>{(Number(c.capacity) === 1 ? tx("{0} · 1 место", [c.name]) : tx("{0} · {1} мест", [c.name, c.capacity]))}</option>)}</select></Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label={tx("Количество мест")}><input className="cb-input" type="number" min={1} value={f.quantity} onChange={(e) => set({ quantity: e.target.value })} data-testid="nb-quantity" /></Field>
          <Field label={tx("Статус")}><select className="cb-input cb-select" value={f.status} onChange={(e) => set({ status: e.target.value })} data-testid="nb-status">
            {(edit ? Object.entries(BOOKING_STATUS) : Object.entries(BOOKING_STATUS).filter(([k]) => ["confirmed", "pending"].includes(k))).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select></Field>
        </div>
      </Group>
      <Group title={tx("Время")}>
        <div className="grid grid-cols-2 gap-3">
          <Field label={tx("Дата")}><DateField value={f.date} onChange={(v) => set({ date: v })} testId="nb-date" /></Field>
          <Field label={tx("Начало")}><TimeField value={f.start_time} onChange={(v) => set({ start_time: v })} testId="nb-time" ariaLabel={tx("Время начала")} /></Field>
        </div>
        <Field label={tx("Длительность")}>
          <div className="flex flex-wrap items-center gap-1.5">
            {DURS.map((m) => <button key={m} type="button" className="cb-quick" aria-pressed={Number(f.duration_minutes) === m} onClick={() => set({ duration_minutes: m })} data-testid={`nb-dur-${m}`}>{durLabel(m)}</button>)}
            <input className="cb-input !h-8 !w-[92px] !rounded-full text-[12.5px]" type="number" step={30} min={15} value={f.duration_minutes} onChange={(e) => set({ duration_minutes: e.target.value })} data-testid="nb-duration" aria-label={tx("Длительность в минутах")} />
            <span className="cb-faint text-[12px]">{tx("мин")}</span>
          </div>
        </Field>
        {avail && (
          <div className={`flex flex-wrap items-center justify-between gap-2 rounded-[12px] px-3 py-2 text-[12.5px] ${okSlot ? "bg-[var(--cb-up-soft)] text-[var(--cb-up)]" : "bg-[var(--cb-down-soft)] text-[var(--cb-down)]"}`} data-testid="nb-availability">
            <span className="font-semibold">{tx("{0}: свободно {1} из {2} · {3}–{4}{5}{6}{7}", [enough ? tx("Места есть") : tx("Мест не хватает"), avail.free, avail.capacity, avail.start.slice(11), avail.end.slice(11), avail.end.slice(0, 10) !== avail.start.slice(0, 10) ? tx(" (+1 день)") : "", !avail.within_hours && tx(" · вне часов работы"), avail.in_past && tx(" · время уже прошло")])}</span>
            {avail.estimated_total != null && <b className="text-[var(--cb-text)]">≈ {money(avail.estimated_total)}</b>}
          </div>
        )}
      </Group>
      <Group title={tx("Клиент")}>
        {edit && booking.customer?.username && <p className="cb-muted flex items-center gap-1.5 text-[12.5px]"><Instagram size={13} />{tx("@{0} — клиент из Instagram", [booking.customer.username])}</p>}
        <div className="grid grid-cols-2 gap-3">
          <Field label={tx("Имя")}><input className="cb-input" value={f.customer_name} onChange={(e) => set({ customer_name: e.target.value })} data-testid="nb-name" /></Field>
          <Field label={tx("Контакт")}><input className="cb-input" value={f.customer_contact} placeholder={tx("Телефон или ник")} onChange={(e) => set({ customer_contact: e.target.value })} data-testid="nb-contact" /></Field>
        </div>
        <Field label={tx("Комментарий")}><textarea className="cb-textarea" rows={2} value={f.note} onChange={(e) => set({ note: e.target.value })} data-testid="nb-note" /></Field>
      </Group>
      {edit && booking.conversation_id && (
        <div className="flex items-center justify-between gap-3 rounded-[14px] px-1">
          <div className="min-w-0"><b className="text-[13px]">{tx("Сообщить клиенту об изменении")}</b><p className="cb-faint text-[12px]">{tx("Отправим сообщение в диалог (шаблон «Бронь изменена»)")}</p></div>
          <Switch on={f.notify_client} onChange={(v) => set({ notify_client: v })} label={tx("Сообщить клиенту")} testId="booking-edit-notify" />
        </div>
      )}
    </Sheet>
  );
}

/* ── page ──────────────────────────────────────────────────────── */
export default function Bookings() {
  const [date, setDate] = useState(todayISO());
  const [status, setStatus] = useState("active");
  const [cat, setCat] = useState("");
  const [qs, setQs] = useState("");
  const [sheet, setSheet] = useState<any | null>(null);
  const cats = useGet<any[]>(["categories"], "/categories");
  const list = useGet<any[]>(["bookings", date], `/bookings?date=${date}`, { refetchInterval: 15000 });
  const load = useGet<any[]>(["day-load", date], `/bookings/day-load?date=${date}`, { refetchInterval: 15000 });
  const send = useSend(INVALIDATE);
  const { fmt: money } = useMoney();
  const active = (cats.data || []).filter((c) => c.active);
  const all = useMemo(() => list.data || [], [list.data]);
  const isActive = (b: any) => ["pending", "confirmed"].includes(b.status);
  const counts = useMemo(() => ({
    active: all.filter(isActive).length, completed: all.filter((b) => b.status === "completed").length,
    cancelled: all.filter((b) => b.status === "cancelled").length, all: all.length,
  }), [all]);
  const shown = all.filter((b) => (status === "all" ? true : status === "active" ? isActive(b) : b.status === status))
    .filter((b) => !cat || b.category_id === cat)
    .filter((b) => !qs || `${who(b)} ${b.customer?.name || ""} ${b.customer?.contact || ""} ${b.note || ""}`.toLowerCase().includes(qs.toLowerCase()));
  const act = all.filter(isActive);
  const seats = act.reduce((s, b) => s + b.quantity, 0);
  const sum = act.reduce((s, b) => s + (b.estimated_total || 0), 0);
  const pending = all.filter((b) => b.status === "pending").length;
  const dash = useGet<any>(["dashboard"], "/dashboard", { refetchInterval: 60000 });
  const clubNow: string = dash.data?.now_local || "";
  const nowH = clubNow && clubNow.slice(0, 10) === date ? Number(clubNow.slice(11, 13)) : -1;
  const clubToday = clubNow ? clubNow.slice(0, 10) : todayISO();
  // open on the club's own "today" (the browser may be in another time zone)
  const [synced, setSynced] = useState(false);
  useEffect(() => { if (clubNow && !synced) { setSynced(true); if (date === todayISO()) setDate(clubNow.slice(0, 10)); } }, [clubNow, synced, date]);
  const upcomingQ = useGet<any[]>(["bookings", "upcoming"], "/bookings?scope=upcoming&status=pending,confirmed", { refetchInterval: 15000 });
  const upcoming = (upcomingQ.data || []).filter((b) => b.start_local.slice(0, 10) !== date).slice(0, 6);
  const nextDay = shift(date, 1);
  const night = (upcomingQ.data || []).filter((b) => b.start_local.slice(0, 10) === nextDay && Number(b.start_local.slice(11, 13)) < 6);

  const remind = async (id: string) => { try { await send.mutateAsync({ url: `/bookings/${id}/remind` }); toast.success(tx("Напоминание отправлено клиенту")); } catch (e) { toast.error(errText(e)); } };
  const change = async (b: any, s: string) => {
    if (s === "cancelled" && !(await confirmDialog({ title: tx("Отменить бронь?"), text: tx("{0} × {1}, {2}–{3}. Места освободятся сразу.", [b.category_name, b.quantity, b.start_local.slice(11), b.end_local.slice(11)]), ok: tx("Отменить бронь"), cancel: tx("Не отменять"), danger: true }))) return;
    try { await send.mutateAsync({ method: "patch", url: `/bookings/${b.id}`, data: { status: s } }); toast.success(s === "completed" ? tx("Бронь завершена") : s === "confirmed" ? (b.status === "pending" && b.conversation_id ? tx("Бронь подтверждена — чек отправлен клиенту") : tx("Бронь подтверждена")) : s === "cancelled" && b.status === "pending" && b.conversation_id ? tx("Бронь отклонена — клиенту отправлено сообщение") : tx("Статус обновлён")); } catch (e) { toast.error(errText(e)); }
  };
  const Quick = ({ b }: { b: any }) => (
    <span className="flex flex-none items-center justify-end gap-0.5" onClick={(e) => e.stopPropagation()}>
      {b.status === "pending" && <Btn size="sm" variant="ghost" onClick={() => change(b, "confirmed")} testId={`booking-confirm-${b.id}`} title={tx("Подтвердить и отправить чек клиенту")}><Check size={14} /></Btn>}
      {b.status === "pending" && <Btn size="sm" variant="ghost" onClick={() => change(b, "cancelled")} testId={`booking-decline-${b.id}`} title={tx("Отклонить — клиенту придёт сообщение об отмене")}><X size={14} /></Btn>}
      {b.receipt_token && b.status !== "cancelled" && <a href={`${API}/receipts/${b.receipt_token}.png`} target="_blank" rel="noreferrer" className="cb-btn cb-btn-ghost cb-btn-sm" data-testid={`booking-receipt-${b.id}`} title={tx("Открыть чек брони")}><ReceiptText size={14} /></a>}
      {b.conversation_id && isActive(b) && <Btn size="sm" variant="ghost" onClick={() => remind(b.id)} testId={`booking-remind-${b.id}`} title={tx("Отправить напоминание клиенту")}><Bell size={14} /></Btn>}
      {b.status === "confirmed" && <Btn size="sm" variant="ghost" onClick={() => change(b, "completed")} testId={`booking-complete-${b.id}`} title={tx("Отметить завершённой")}><CheckCheck size={14} /></Btn>}
      <Btn size="sm" variant="ghost" onClick={() => setSheet(b)} testId={`booking-edit-${b.id}`} title={tx("Изменить бронь")}><Pencil size={14} /></Btn>
    </span>
  );
  const TimeCell = ({ b }: { b: any }) => (
    <>
      <b className="whitespace-nowrap">{b.start_local.slice(11)}–{b.end_local.slice(11)}{b.end_local.slice(0, 10) !== b.start_local.slice(0, 10) && <span className="cb-faint"> +1</span>}</b>
      {b.late_eta && <span className="block text-[11px] font-semibold text-[var(--cb-warn)]">{tx("опаздывает · будет {0}", [b.late_eta.slice(11)])}</span>}
      {b.reminder_state === "sent" && <span className="cb-faint block text-[11px] font-medium">{tx("напоминание отправлено")}</span>}
    </>
  );

  return (
    <div className="grid gap-3" data-testid="bookings-page">
      <Pane className="flex flex-wrap items-center justify-between gap-2.5 !py-2.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <Btn size="sm" variant="ghost" onClick={() => setDate(shift(date, -1))} testId="day-prev" title={tx("Предыдущий день")}><ChevronLeft size={16} /></Btn>
          <DateField value={date} onChange={setDate} testId="bookings-date" className="!h-9 !w-auto min-w-[148px]" />
          <Btn size="sm" variant="ghost" onClick={() => setDate(shift(date, 1))} testId="day-next" title={tx("Следующий день")}><ChevronRight size={16} /></Btn>
          <b className="ml-1 text-[14px] capitalize max-sm:hidden">{ruDate(date)}</b>
          {date !== clubToday && <Btn size="sm" onClick={() => setDate(clubToday)} testId="day-today">{tx("Сегодня")}</Btn>}
        </div>
        <Btn variant="ink" onClick={() => setSheet({})} testId="new-booking-btn"><CalendarPlus size={15} />{tx("Новая бронь")}</Btn>
      </Pane>

      {upcoming.length > 0 && (
        <Pane className="cb-scroll flex items-center gap-2 overflow-x-auto !py-2.5 sm:flex-wrap" testId="bookings-upcoming">
          <b className="mr-1 flex-none whitespace-nowrap text-[12.5px]">{tx("Ближайшие брони:")}</b>
          {upcoming.map((b) => (
            <button key={b.id} type="button" className="cb-quick flex-none whitespace-nowrap" onClick={() => setDate(b.start_local.slice(0, 10))} data-testid={`upcoming-${b.id}`}
              title={tx("Открыть этот день")}>
              <span className="capitalize">{ruShort(b.start_local.slice(0, 10))}</span>&nbsp;· <b>{b.start_local.slice(11)}</b>&nbsp;· {b.category_name} × {b.quantity}{b.customer?.username ? ` · @${b.customer.username}` : ""}
            </button>
          ))}
        </Pane>
      )}

      <div className="grid grid-cols-2 gap-2.5 lg:grid-cols-4" data-testid="bookings-summary">
        <Stat icon={<CalendarClock size={12} />} label={tx("Активных броней")} value={counts.active} sub={pending ? tx("ждут подтверждения: {0}", [pending]) : tx("все подтверждены")} testId="stat-active" />
        <Stat icon={<UserRound size={12} />} label={tx("Мест занято")} value={seats} sub={tx("в {0} категориях", [new Set(act.map((b) => b.category_id)).size])} testId="stat-seats" />
        <Stat icon={<Wallet size={12} />} label={tx("Ожидаемая выручка")} value={money(sum)} sub={tx("по тарифам категорий")} testId="stat-sum" />
        <Stat icon={<Flame size={12} />} label={tx("Опоздания")} value={act.filter((b) => b.late_eta).length} sub={tx("напоминаний: {0}", [act.filter((b) => b.reminder_state === "sent").length])} testId="stat-late" />
      </div>

      <FloorPlan date={date} clubNow={clubNow} onOpen={(id) => { const b = all.find((x) => x.id === id) || (upcomingQ.data || []).find((x) => x.id === id); if (b) setSheet(b); }} />

      <Pane testId="day-load" delay={0.04}>
        <PaneHead icon={<Clock />} title={tx("Загрузка по часам")} hint={tx("Пиковая занятость категории внутри часа. Нажмите на строку — покажем брони только этой категории.")}
          right={<span className="cb-heat-legend cb-faint flex items-center gap-1 text-[11px] font-semibold">0%{[0, 1, 2, 3, 4].map((i) => <i key={i} style={{ background: `var(--cb-heat-${i})` }} />)}100%</span>} />
        {load.isLoading ? <Loading rows={4} /> : (
          <div className="cb-scroll overflow-x-auto p-1">
            <div className="grid min-w-[860px] gap-[3px]" style={{ gridTemplateColumns: "clamp(96px,10vw,150px) repeat(24, minmax(0,1fr))" }}>
              <span />{Array.from({ length: 24 }, (_, h) => <span key={h} className={`text-center text-[10.5px] font-semibold ${h === nowH ? "text-[var(--cb-text)]" : "cb-faint"}`}>{String(h).padStart(2, "0")}</span>)}
              {(load.data || []).map((row) => [
                <button key={row.category_id} type="button" onClick={() => setCat(cat === row.category_id ? "" : row.category_id)} data-testid={`heat-row-${row.category_id}`}
                  className={`truncate rounded-[8px] pr-2 text-left text-[12.5px] font-semibold leading-[24px] transition-colors ${cat === row.category_id ? "bg-[var(--cb-pill)] px-2 text-[var(--cb-on-pill)]" : "hover:text-[var(--cb-text)]"}`}>{row.name}</button>,
                ...row.cells.map((c: any, h: number) => {
                  const r = row.capacity ? c.used / row.capacity : 0;
                  const lvl = !c.used ? 0 : r <= 0.25 ? 1 : r <= 0.5 ? 2 : r < 1 ? 3 : 4;
                  return <span key={row.category_id + c.time} title={tx("{0}, {1}: занято {2} из {3}", [row.name, c.time, c.used, row.capacity])} className={`cb-heatcell ${h === nowH ? "is-now" : ""}`}
                    style={{ background: `var(--cb-heat-${lvl})`, color: lvl >= 3 ? "var(--cb-on-pill)" : "var(--cb-text)" }}>{c.used ? c.used : ""}</span>;
                }),
              ])}
            </div>
          </div>
        )}
      </Pane>

      <Pane testId="bookings-list" delay={0.08}>
        <PaneHead icon={<CalendarClock />} title={tx("Брони на день")} hint={tx("Нажмите на бронь, чтобы изменить время, места, клиента или статус")}
          right={<PillTabs layoutId="bk-status" variant="glass" label={tx("Статус")} value={status} onSelect={setStatus}
            items={[{ id: "active", label: tx("Активные"), count: counts.active }, { id: "completed", label: tx("Завершённые"), count: counts.completed }, { id: "cancelled", label: tx("Отменённые"), count: counts.cancelled }, { id: "all", label: tx("Все") }]} />} />
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <label className="relative min-w-[180px] flex-1 sm:max-w-[280px]"><Search size={14} className="cb-faint pointer-events-none absolute left-3 top-1/2 -translate-y-1/2" /><input className="cb-input !h-9 !pl-8 text-[13px]" placeholder={tx("Клиент, контакт, комментарий")} value={qs} onChange={(e) => setQs(e.target.value)} data-testid="bookings-search" /></label>
          <select className="cb-input cb-select !h-9 !w-auto text-[13px]" value={cat} onChange={(e) => setCat(e.target.value)} data-testid="bookings-category-filter" aria-label={tx("Категория")}>
            <option value="">{tx("Все категории")}</option>{(cats.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          {(cat || qs) && <Btn size="sm" variant="ghost" onClick={() => { setCat(""); setQs(""); }} testId="bookings-reset-filters">{tx("Сбросить")}</Btn>}
        </div>
        {night.length > 0 && (
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-[12px] bg-[var(--cb-well)] px-3 py-2 text-[12.5px]" data-testid="bookings-night">
            <span>{tx("После полуночи ({0}):", [ruShort(nextDay)])} <b>{night.length}</b> {night.length === 1 ? tx("бронь") : tx("брони")} — {night.map((b) => `${b.start_local.slice(11)} ${b.category_name}`).join(", ")}</span>
            <Btn size="sm" onClick={() => setDate(nextDay)} testId="bookings-night-open">{tx("Показать")}</Btn>
          </div>
        )}
        {list.isLoading ? <Loading rows={4} /> : !shown.length ? (
          <Empty icon={<CalendarX2 size={19} />} title={all.length ? tx("Ничего не найдено") : tx("На этот день броней нет")} hint={all.length ? tx("Попробуйте другой статус или сбросьте фильтры.") : tx("Брони создаются AI из Direct или вручную.")}
            action={all.length ? <Btn size="sm" onClick={() => { setStatus("all"); setCat(""); setQs(""); }}>{tx("Показать все")}</Btn> : <Btn size="sm" variant="ink" onClick={() => setSheet({})}><CalendarPlus size={14} />{tx("Новая бронь")}</Btn>} />
        ) : (
          <>
            <div className="cb-scroll overflow-x-auto max-md:hidden">
              <table className="cb-table min-w-[820px] text-[13px]">
                <thead><tr><th>{tx("Время")}</th><th>{tx("Категория")}</th><th className="text-right">{tx("Мест")}</th><th>{tx("Клиент")}</th><th>{tx("Источник")}</th><th className="text-right">{tx("Сумма")}</th><th>{tx("Статус")}</th><th /></tr></thead>
                <Stagger as="tbody">{shown.map((b) => (
                  <StaggerItem as="tr" key={b.id} testId={`booking-row-${b.id}`} className={`is-click ${isActive(b) ? "" : "opacity-60"}`} onClick={() => setSheet(b)}>
                    <td><TimeCell b={b} /></td>
                    <td>{b.category_name}</td>
                    <td className="text-right font-semibold">{b.quantity}</td>
                    <td><b className="block font-semibold">{who(b)}</b>{(b.customer?.contact || b.note) && <span className="cb-faint block max-w-[220px] truncate text-[11.5px]">{[b.customer?.contact, b.note].filter(Boolean).join(" · ")}</span>}</td>
                    <td><Chip>{b.source === "ai" ? "AI" : b.source === "manual" ? tx("Вручную") : b.source}</Chip></td>
                    <td className="whitespace-nowrap text-right">{b.estimated_total != null ? money(b.estimated_total) : "—"}</td>
                    <td><Chip tone={bookingState(b, clubNow).tone} testId={`booking-status-${b.id}`}>{bookingState(b, clubNow).label}</Chip>{b.decided_by && b.status !== "pending" && <span className="cb-faint mt-0.5 block max-w-[150px] truncate text-[11px]" title={b.decided_by}>{b.decided_via === "telegram" ? "Telegram" : tx("Панель")} · {String(b.decided_by).split("@")[0]}</span>}</td>
                    <td><Quick b={b} /></td>
                  </StaggerItem>
                ))}</Stagger>
              </table>
            </div>
            <Stagger className="grid gap-2 md:hidden" testId="bookings-cards">{shown.map((b) => (
              <StaggerItem key={b.id} testId={`booking-row-card-${b.id}`}>
                <div role="button" tabIndex={0} className={`cb-card-row ${isActive(b) ? "" : "opacity-60"}`} onClick={() => setSheet(b)} onKeyDown={(e) => e.key === "Enter" && setSheet(b)}>
                  <div className="flex items-start justify-between gap-2"><div className="min-w-0 text-[14px]"><TimeCell b={b} /></div><Chip tone={bookingState(b, clubNow).tone}>{bookingState(b, clubNow).label}</Chip></div>
                  <div className="flex items-center justify-between gap-2 text-[13px]"><span className="min-w-0 truncate">{b.category_name} × <b>{b.quantity}</b> · {who(b)}</span><b className="flex-none">{b.estimated_total != null ? money(b.estimated_total) : ""}</b></div>
                  <div className="flex items-center justify-between gap-2"><Chip>{b.source === "ai" ? "AI" : tx("Вручную")}</Chip><Quick b={b} /></div>
                </div>
              </StaggerItem>
            ))}</Stagger>
          </>
        )}
      </Pane>
      {sheet && <BookingSheet key={sheet.id || "new"} booking={sheet.id ? sheet : null} onClose={() => setSheet(null)} cats={active} date={date} clubNow={clubNow} />}
    </div>
  );
}
