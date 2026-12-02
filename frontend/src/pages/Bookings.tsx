import { useState } from "react";
import { toast } from "sonner";
import { Bell, CalendarPlus, ChevronLeft, ChevronRight, CalendarX2 } from "lucide-react";
import { BOOKING_STATUS, Btn, Chip, Empty, Field, Loading, Pane, PaneHead, PillTabs, Sheet } from "@/components/corbel/ui";
import { errText, localDT, ruDate, todayISO, useApi, useGet, useSend } from "@/lib/api";

const shift = (iso: string, d: number) => { const x = new Date(`${iso}T12:00`); x.setDate(x.getDate() + d); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`; };

function NewBooking({ open, onClose, cats, date }: { open: boolean; onClose: () => void; cats: any[]; date: string }) {
  const api = useApi();
  const send = useSend([["bookings"], ["day-load"], ["dashboard"]]);
  const [f, setF] = useState<any>({ category_id: "", quantity: 1, date, start_time: "19:00", duration_minutes: 120, customer_name: "", customer_contact: "", note: "", status: "confirmed" });
  const [avail, setAvail] = useState<any>(null);
  const set = (p: any) => { setF({ ...f, ...p }); setAvail(null); };
  const cid = f.category_id || cats[0]?.id;
  const check = async () => {
    try { setAvail((await api.get("/bookings/availability", { params: { category_id: cid, date: f.date, start_time: f.start_time, duration_minutes: f.duration_minutes } })).data); } catch (e) { toast.error(errText(e)); }
  };
  const submit = async () => {
    try { await send.mutateAsync({ url: "/bookings", data: { ...f, category_id: cid, quantity: Number(f.quantity), duration_minutes: Number(f.duration_minutes) } }); toast.success("Бронь создана"); onClose(); }
    catch (e: any) { const d = e?.response?.data?.detail; toast.error(errText(e) + (d?.available != null ? ` (свободно: ${d.available})` : "")); }
  };
  return (
    <Sheet open={open} onClose={onClose} title="Новая бронь" testId="new-booking-sheet">
      <Field label="Категория"><select className="cb-input cb-select" value={cid} onChange={(e) => set({ category_id: e.target.value })} data-testid="nb-category">{cats.map((c) => <option key={c.id} value={c.id}>{c.name} · {c.capacity} мест</option>)}</select></Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Количество"><input className="cb-input" type="number" min={1} value={f.quantity} onChange={(e) => set({ quantity: e.target.value })} data-testid="nb-quantity" /></Field>
        <Field label="Дата"><input className="cb-input" type="date" value={f.date} onChange={(e) => set({ date: e.target.value })} data-testid="nb-date" /></Field>
        <Field label="Начало"><input className="cb-input" type="time" value={f.start_time} onChange={(e) => set({ start_time: e.target.value })} data-testid="nb-time" /></Field>
        <Field label="Длительность, мин"><input className="cb-input" type="number" step={30} min={30} value={f.duration_minutes} onChange={(e) => set({ duration_minutes: e.target.value })} data-testid="nb-duration" /></Field>
        <Field label="Имя клиента"><input className="cb-input" value={f.customer_name} onChange={(e) => set({ customer_name: e.target.value })} data-testid="nb-name" /></Field>
        <Field label="Контакт"><input className="cb-input" value={f.customer_contact} onChange={(e) => set({ customer_contact: e.target.value })} /></Field>
      </div>
      <Field label="Комментарий"><textarea className="cb-textarea" rows={2} value={f.note} onChange={(e) => set({ note: e.target.value })} /></Field>
      <Field label="Статус"><select className="cb-input cb-select" value={f.status} onChange={(e) => set({ status: e.target.value })}><option value="confirmed">Подтверждена</option><option value="pending">Ожидает</option></select></Field>
      {avail && <div className={`rounded-[14px] p-3 text-[13px] ${avail.free >= Number(f.quantity) && avail.within_hours ? "bg-[var(--cb-up-soft)]" : "bg-[var(--cb-down-soft)]"}`} data-testid="nb-availability">
        Свободно <b>{avail.free}</b> из {avail.capacity} · {localDT(avail.start)}–{avail.end.slice(11)}{!avail.within_hours && " · вне часов работы"}</div>}
      <div className="flex gap-2"><Btn onClick={check} testId="nb-check-btn">Проверить места</Btn><Btn variant="ink" onClick={submit} loading={send.isPending} testId="nb-submit-btn">Создать бронь</Btn></div>
    </Sheet>
  );
}

export default function Bookings() {
  const [date, setDate] = useState(todayISO());
  const [status, setStatus] = useState("active");
  const [open, setOpen] = useState(false);
  const cats = useGet<any[]>(["categories"], "/categories");
  const st = status === "active" ? "pending,confirmed" : status === "all" ? "" : status;
  const list = useGet<any[]>(["bookings", date, st], `/bookings?date=${date}&status=${st}`, { refetchInterval: 15000 });
  const load = useGet<any[]>(["day-load", date], `/bookings/day-load?date=${date}`, { refetchInterval: 15000 });
  const send = useSend([["bookings"], ["day-load"], ["dashboard"]]);
  const remind = async (id: string) => { try { await send.mutateAsync({ url: `/bookings/${id}/remind` }); toast.success("Напоминание отправлено клиенту"); } catch (e) { toast.error(errText(e)); } };
  const change = async (id: string, s: string) => { try { await send.mutateAsync({ method: "patch", url: `/bookings/${id}`, data: { status: s } }); toast.success("Статус обновлён"); } catch (e) { toast.error(errText(e)); } };
  const active = (cats.data || []).filter((c) => c.active);
  return (
    <div className="grid gap-3" data-testid="bookings-page">
      <Pane className="flex flex-wrap items-center justify-between gap-3 !py-3.5">
        <div className="flex items-center gap-2">
          <Btn size="sm" variant="ghost" onClick={() => setDate(shift(date, -1))} testId="day-prev"><ChevronLeft size={16} /></Btn>
          <input type="date" className="cb-input !h-10 !w-auto" value={date} onChange={(e) => setDate(e.target.value)} data-testid="bookings-date" />
          <Btn size="sm" variant="ghost" onClick={() => setDate(shift(date, 1))} testId="day-next"><ChevronRight size={16} /></Btn>
          <b className="ml-1 text-[14px] capitalize max-sm:hidden">{ruDate(date)}</b>
          {date !== todayISO() && <Btn size="sm" onClick={() => setDate(todayISO())}>Сегодня</Btn>}
        </div>
        <Btn variant="ink" onClick={() => setOpen(true)} testId="new-booking-btn"><CalendarPlus size={15} />Новая бронь</Btn>
      </Pane>

      <Pane testId="day-load">
        <PaneHead title="Загрузка по часам" hint="Пиковая занятость каждой категории внутри часа" />
        {load.isLoading ? <Loading /> : (
          <div className="cb-scroll overflow-x-auto">
            <div className="grid min-w-[900px] gap-1.5" style={{ gridTemplateColumns: "150px repeat(24, minmax(0,1fr))" }}>
              <span />{Array.from({ length: 24 }, (_, h) => <span key={h} className="cb-faint text-center text-[10.5px] font-semibold">{String(h).padStart(2, "0")}</span>)}
              {(load.data || []).map((row) => [
                <span key={row.category_id} className="truncate pr-2 text-[12.5px] font-semibold leading-[26px]">{row.name}</span>,
                ...row.cells.map((c: any) => {
                  const r = row.capacity ? c.used / row.capacity : 0;
                  return <span key={row.category_id + c.time} title={`${row.name} ${c.time}: ${c.used}/${row.capacity}`} className="cb-heatcell"
                    style={{ background: c.used ? `color-mix(in oklab, var(--cb-down) ${Math.round(18 + r * 70)}%, var(--cb-well))` : "var(--cb-well)" }} />;
                }),
              ])}
            </div>
          </div>
        )}
      </Pane>

      <Pane testId="bookings-list">
        <PaneHead title="Брони на день" right={<PillTabs layoutId="bk-status" variant="glass" label="Статус" value={status} onSelect={setStatus} items={[{ id: "active", label: "Активные" }, { id: "completed", label: "Завершённые" }, { id: "cancelled", label: "Отменённые" }, { id: "all", label: "Все" }]} />} />
        {list.isLoading ? <Loading /> : !list.data?.length ? <Empty icon={<CalendarX2 size={20} />} title="На этот день броней нет" hint="Брони создаются AI из Direct или вручную." /> : (
          <div className="cb-scroll overflow-x-auto"><table className="cb-table min-w-[760px] text-[13.5px]">
            <thead><tr><th>Время</th><th>Категория</th><th>Мест</th><th>Клиент</th><th>Источник</th><th>Сумма</th><th>Статус</th><th /></tr></thead>
            <tbody>{list.data.map((b) => (
              <tr key={b.id} data-testid={`booking-row-${b.id}`}>
                <td className="whitespace-nowrap font-semibold">{b.start_local.slice(11)}–{b.end_local.slice(11)}{b.end_local.slice(0, 10) !== b.start_local.slice(0, 10) && <span className="cb-faint"> +1</span>}
                  {b.late_eta && <span className="block text-[11px] font-semibold text-[var(--cb-warn)]">опаздывает · будет {b.late_eta.slice(11)}</span>}
                  {b.reminder_state === "sent" && <span className="cb-faint block text-[11px] font-medium">напоминание отправлено</span>}</td>
                <td>{b.category_name}</td><td>{b.quantity}</td>
                <td>{b.customer?.username ? `@${b.customer.username}` : b.customer?.name || "—"}</td>
                <td><Chip>{b.source === "ai" ? "AI" : b.source === "manual" ? "Вручную" : b.source}</Chip></td>
                <td>{b.total != null ? b.total.toLocaleString("ru-RU") : "—"}</td>
                <td><Chip tone={BOOKING_STATUS[b.status]?.tone}>{BOOKING_STATUS[b.status]?.label}</Chip></td>
                <td className="whitespace-nowrap text-right">
                  {b.conversation_id && ["pending", "confirmed"].includes(b.status) && <Btn size="sm" variant="ghost" onClick={() => remind(b.id)} testId={`booking-remind-${b.id}`} title="Отправить напоминание клиенту"><Bell size={14} /></Btn>}
                  <select aria-label="Изменить статус" className="cb-input cb-select !h-9 !w-[150px] text-[12.5px]" value={b.status} onChange={(e) => change(b.id, e.target.value)} data-testid={`booking-status-${b.id}`}>
                    {Object.entries(BOOKING_STATUS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
                  </select>
                </td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
      </Pane>
      {open && <NewBooking open={open} onClose={() => setOpen(false)} cats={active} date={date} />}
    </div>
  );
}
