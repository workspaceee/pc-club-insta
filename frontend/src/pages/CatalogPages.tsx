import { useState } from "react";
import { toast } from "sonner";
import { AlarmClock, CalendarCog, Clock3, Pencil, Plus, Trash2, Layers, Tag } from "lucide-react";
import { Btn, Chip, Empty, Field, Loading, Pane, PaneHead, SaveBar, Sheet, Stagger, StaggerItem, Switch, SwitchRow, TimeField, confirmDialog } from "@/components/corbel/ui";
import { errText, useGet, useSend } from "@/lib/api";
import { useSettingsForm } from "@/lib/useSettingsForm";
import { useMoney } from "@/lib/money";

const TKIND: Record<string, string> = { tariff: "Тариф", package: "Пакет", service: "Услуга", promo: "Акция" };
const UNIT: Record<string, string> = { hour: "за час", package: "за пакет", session: "за сеанс", item: "за шт." };
const CKIND: Record<string, string> = { pc: "Компьютеры", room: "Комната", console: "Консоль", other: "Другое" };

function useCrud(key: string, base: string, label: string) {
  const send = useSend([[key], ["dashboard"]]);
  const save = async (doc: any, done: () => void) => {
    const { id, created_at, updated_at, category_name, ...body } = doc;
    try { await send.mutateAsync(id ? { method: "put", url: `${base}/${id}`, data: body } : { url: base, data: body }); toast.success(`${label}: изменения сохранены`); done(); }
    catch (e) { toast.error(errText(e)); }
  };
  const remove = async (doc: any) => {
    if (!(await confirmDialog({ title: `Удалить «${doc.name}»?`, text: "Запись скроется из панели и ответов AI. Данные сохраняются в базе.", ok: "Удалить", danger: true }))) return;
    try { await send.mutateAsync({ method: "delete", url: `${base}/${doc.id}` }); toast.success("Удалено"); } catch (e) { toast.error(errText(e)); }
  };
  return { save, remove, saving: send.isPending };
}

export function TariffsPage() {
  const tariffs = useGet<any[]>(["tariffs"], "/tariffs");
  const cats = useGet<any[]>(["categories"], "/categories");
  const { fmt: money, symbol: cur } = useMoney();
  const crud = useCrud("tariffs", "/tariffs", "Тариф");
  const [edit, setEdit] = useState<any>(null);
  return (
    <div className="grid gap-3" data-testid="tariffs-page">
      <Pane>
        <PaneHead icon={<Tag />} title="Тарифы, пакеты и услуги" hint="AI называет цены только из этого списка; стоимость брони считается по часовому тарифу категории"
          right={<Btn size="sm" variant="ink" onClick={() => setEdit({ name: "", kind: "tariff", category_id: cats.data?.[0]?.id || null, price: 0, unit: "hour", duration_minutes: null, conditions: "", active: true, sort: 0 })} testId="tariff-add-btn"><Plus size={14} />Добавить</Btn>} />
        {tariffs.isLoading ? <Loading rows={4} /> : !tariffs.data?.length ? <Empty icon={<Tag size={20} />} title="Тарифов пока нет" /> : (
          <div className="cb-scroll overflow-x-auto"><table className="cb-table min-w-[720px] text-[13.5px]">
            <thead><tr><th>Название</th><th>Тип</th><th>Категория</th><th>Цена</th><th>Условия</th><th>Активен</th><th /></tr></thead>
            <Stagger as="tbody">{tariffs.data.map((t) => (
              <StaggerItem as="tr" key={t.id} className={`is-click ${t.active ? "" : "opacity-55"}`} testId={`tariff-row-${t.id}`} onClick={() => setEdit({ ...t })}>
                <td className="font-semibold">{t.name}</td><td><Chip>{TKIND[t.kind] || t.kind}</Chip></td><td>{t.category_name || "—"}</td>
                <td className="whitespace-nowrap"><b>{money(t.price)}</b> <span className="cb-faint">{UNIT[t.unit]}</span></td>
                <td className="cb-muted max-w-[260px] truncate">{t.conditions || "—"}</td>
                <td onClick={(e) => e.stopPropagation()}><Switch on={t.active} onChange={(v) => crud.save({ ...t, active: v }, () => {})} label="Активен" testId={`tariff-active-${t.id}`} /></td>
                <td className="whitespace-nowrap text-right" onClick={(e) => e.stopPropagation()}><Btn size="sm" variant="ghost" onClick={() => setEdit({ ...t })} testId={`tariff-edit-${t.id}`} title="Изменить"><Pencil size={14} /></Btn><Btn size="sm" variant="ghost" onClick={() => crud.remove(t)} testId={`tariff-delete-${t.id}`} title="Удалить"><Trash2 size={14} /></Btn></td>
              </StaggerItem>
            ))}</Stagger>
          </table></div>
        )}
      </Pane>
      <Sheet open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? "Изменить тариф" : "Новый тариф"} testId="tariff-sheet">
        {edit && <>
          <Field label="Название"><input className="cb-input" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} data-testid="tariff-name" /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Тип"><select className="cb-input cb-select" value={edit.kind} onChange={(e) => setEdit({ ...edit, kind: e.target.value })}>{Object.entries(TKIND).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
            <Field label="Категория"><select className="cb-input cb-select" value={edit.category_id || ""} onChange={(e) => setEdit({ ...edit, category_id: e.target.value || null })} data-testid="tariff-category"><option value="">Без категории</option>{(cats.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
            <Field label={`Цена, ${cur}`}><input className="cb-input" type="number" min={0} value={edit.price} onChange={(e) => setEdit({ ...edit, price: Number(e.target.value) })} data-testid="tariff-price" /></Field>
            <Field label="Единица"><select className="cb-input cb-select" value={edit.unit} onChange={(e) => setEdit({ ...edit, unit: e.target.value })}>{Object.entries(UNIT).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
            {edit.unit === "package" && <Field label="Длительность пакета, мин"><input className="cb-input" type="number" value={edit.duration_minutes || ""} onChange={(e) => setEdit({ ...edit, duration_minutes: e.target.value ? Number(e.target.value) : null })} /></Field>}
          </div>
          <Field label="Условия" hint="Например: «будни до 16:00», «с 22:00 до 08:00»"><textarea className="cb-textarea" rows={3} value={edit.conditions} onChange={(e) => setEdit({ ...edit, conditions: e.target.value })} /></Field>
          <Btn variant="ink" className="justify-self-start" onClick={() => crud.save(edit, () => setEdit(null))} loading={crud.saving} testId="tariff-save-btn">Сохранить</Btn>
        </>}
      </Sheet>
    </div>
  );
}

const DAYS: [string, string][] = [["mon", "Понедельник"], ["tue", "Вторник"], ["wed", "Среда"], ["thu", "Четверг"], ["fri", "Пятница"], ["sat", "Суббота"], ["sun", "Воскресенье"]];
const TZ = ["Europe/Kaliningrad", "Europe/Moscow", "Europe/Samara", "Asia/Yekaterinburg", "Asia/Omsk", "Asia/Novosibirsk", "Asia/Krasnoyarsk", "Asia/Irkutsk", "Asia/Vladivostok", "Asia/Almaty", "Asia/Tashkent", "Europe/Minsk", "Europe/Kyiv", "Asia/Tbilisi", "Asia/Yerevan", "Asia/Baku"];

export function BookingSettingsPage() {
  const cats = useGet<any[]>(["categories"], "/categories");
  const crud = useCrud("categories", "/categories", "Категория");
  const f = useSettingsForm<any>("/settings/booking_rules", "s-booking");
  const [edit, setEdit] = useState<any>(null);
  const r = f.form;
  const num = (k: string, label: string, hint?: string) => <Field label={label} hint={hint}><input className="cb-input" type="number" value={r[k]} onChange={(e) => f.set({ [k]: Number(e.target.value) })} data-testid={`rule-${k}`} /></Field>;
  const day = (d: string, p: any) => f.set({ working_hours: { ...r.working_hours, [d]: { ...r.working_hours[d], ...p } } });
  return (
    <div className="grid gap-3" data-testid="booking-settings-page">
      <Pane>
        <PaneHead icon={<Layers />} title="Категории мест" hint="Количество мест — основа расчёта доступности. AI никогда не создаст бронь сверх вместимости."
          right={<Btn size="sm" variant="ink" onClick={() => setEdit({ name: "", capacity: 1, description: "", kind: "pc", active: true, sort: (cats.data?.length || 0) + 1 })} testId="category-add-btn"><Plus size={14} />Добавить</Btn>} />
        {cats.isLoading ? <Loading rows={2} /> : !cats.data?.length ? <Empty icon={<Layers size={20} />} title="Нет категорий" /> : (
          <Stagger as="div" className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-5">
            {cats.data.map((c) => (
              <StaggerItem as="div" key={c.id} className={`cb-card-row !gap-0 !p-3.5 ${c.active ? "" : "opacity-55"}`} testId={`category-${c.id}`}>
                <div className="mb-2 flex items-start justify-between gap-2"><div><b className="text-[14.5px]">{c.name}</b><p className="cb-faint text-[12px]">{CKIND[c.kind] || c.kind}</p></div><Switch on={c.active} onChange={(v) => crud.save({ ...c, active: v }, () => {})} label="Активна" testId={`category-active-${c.id}`} /></div>
                <p className="text-[22px] font-semibold tracking-[-0.03em]">{c.capacity}<span className="cb-muted ml-1 text-[13px] font-semibold">мест</span></p>
                <p className="cb-muted mb-1.5 line-clamp-2 min-h-[34px] text-[12.5px]">{c.description}</p>
                <div className="flex gap-1"><Btn size="sm" variant="ghost" onClick={() => setEdit({ ...c })} testId={`category-edit-${c.id}`}><Pencil size={14} />Изменить</Btn><Btn size="sm" variant="ghost" onClick={() => crud.remove(c)} testId={`category-delete-${c.id}`} title="Удалить"><Trash2 size={14} /></Btn></div>
              </StaggerItem>
            ))}
          </Stagger>
        )}
      </Pane>
      {!r ? <Loading rows={4} /> : (
        <div className="grid items-start gap-3 xl:grid-cols-2">
          <Pane delay={0.05}>
            <PaneHead icon={<Clock3 />} title="Часы работы" hint="Закрытие после полуночи (например 02:00) означает следующий день" />
            <div className="grid gap-1.5">
              <SwitchRow title="Круглосуточно (24/7)" on={r.open_24_7} onChange={(v) => f.set({ open_24_7: v })} testId="rule-247" />
              {!r.open_24_7 && DAYS.map(([d, label]) => (
                <div key={d} className={`cb-hours-row ${r.working_hours[d].closed ? "opacity-60" : ""}`} data-testid={`hours-${d}`}>
                  <span className="text-[13px] font-semibold">{label}{r.working_hours[d].closed && <span className="cb-faint block text-[11px] font-medium">выходной</span>}</span>
                  <TimeField className="!h-9" disabled={r.working_hours[d].closed} value={r.working_hours[d].open} onChange={(v) => day(d, { open: v })} ariaLabel={`${label} открытие`} testId={`hours-${d}-open`} />
                  <TimeField className="!h-9" disabled={r.working_hours[d].closed} value={r.working_hours[d].close} onChange={(v) => day(d, { close: v })} ariaLabel={`${label} закрытие`} testId={`hours-${d}-close`} />
                  <span className="flex items-center gap-2 text-[12px]"><Switch on={!r.working_hours[d].closed} onChange={(v) => day(d, { closed: !v })} label={`${label} работает`} /></span>
                </div>
              ))}
            </div>
          </Pane>
          <Pane delay={0.1}>
            <PaneHead icon={<CalendarCog />} title="Правила бронирования" hint="Проверяются сервером перед созданием каждой брони" />
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Часовой пояс клуба"><select className="cb-input cb-select" value={r.timezone} onChange={(e) => f.set({ timezone: e.target.value })} data-testid="rule-timezone">{[...new Set([r.timezone, ...TZ])].map((z) => <option key={z} value={z}>{z}</option>)}</select></Field>
              <Field label="Статус брони от AI"><select className="cb-input cb-select" value={r.default_status} onChange={(e) => f.set({ default_status: e.target.value })} data-testid="rule-default-status"><option value="confirmed">Сразу подтверждена</option><option value="pending">Ожидает подтверждения</option></select></Field>
              {num("slot_step_minutes", "Шаг времени, мин")}{num("min_lead_minutes", "Минимум до начала, мин")}
              {num("min_duration_minutes", "Мин. длительность, мин")}{num("max_duration_minutes", "Макс. длительность, мин")}
              {num("max_days_ahead", "Бронь не дальше, чем на (дней)")}
            </div>
          </Pane>
          <Pane delay={0.15} className="xl:col-span-2" testId="late-reminders">
            <PaneHead icon={<AlarmClock />} title="Опоздания и напоминания" hint="Как AI реагирует на «опаздываю» и когда напоминает клиенту о брони" />
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {num("late_hold_minutes", "Держим место после начала, мин", "Опоздание в эти минуты — AI просто подтверждает, что ждём")}
              <Field label="Если опаздывает дольше" hint="Сдвиг уменьшает время брони, конец остаётся прежним">
                <select className="cb-input cb-select" value={r.late_policy} onChange={(e) => f.set({ late_policy: e.target.value })} data-testid="rule-late-policy">
                  <option value="shift">Сдвинуть начало брони</option><option value="handoff">Передать менеджеру</option>
                </select>
              </Field>
              {num("reminder_minutes_before", "Напоминать за, мин", "Проверка идёт каждые 15 минут")}
              <div className="self-end"><SwitchRow title="Напоминания включены" on={r.reminders_enabled} onChange={(v) => f.set({ reminders_enabled: v })} testId="rule-reminders" /></div>
            </div>
          </Pane>
        </div>
      )}
      {r && <SaveBar dirty={f.dirty} saving={f.saving} onSave={() => f.save()} onReset={f.reset} savedAt={f.savedAt} />}
      <Sheet open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? "Изменить категорию" : "Новая категория"} testId="category-sheet">
        {edit && <>
          <Field label="Название"><input className="cb-input" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} data-testid="category-name" /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Количество мест"><input className="cb-input" type="number" min={0} value={edit.capacity} onChange={(e) => setEdit({ ...edit, capacity: Number(e.target.value) })} data-testid="category-capacity" /></Field>
            <Field label="Тип"><select className="cb-input cb-select" value={edit.kind} onChange={(e) => setEdit({ ...edit, kind: e.target.value })}>{Object.entries(CKIND).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
          </div>
          <Field label="Описание" hint="Оборудование, особенности — AI может рассказать клиенту"><textarea className="cb-textarea" rows={3} value={edit.description} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></Field>
          <Btn variant="ink" className="justify-self-start" onClick={() => crud.save(edit, () => setEdit(null))} loading={crud.saving} testId="category-save-btn">Сохранить</Btn>
        </>}
      </Sheet>
    </div>
  );
}
