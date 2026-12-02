import { useNavigate } from "react-router-dom";
import { CalendarCog, CalendarHeart, FlaskConical, HandHelping, MessagesSquare, ShieldCheck, Sparkles } from "lucide-react";
import { Btn, Chip, Loading, Pane, PaneHead, SaveBar, Stagger, StaggerItem, Switch } from "@/components/corbel/ui";
import { useGet } from "@/lib/api";
import { useSettingsForm } from "@/lib/useSettingsForm";

import { tx } from "@/lib/i18n";
type Rule = { title: string; does: string; examples?: string[]; setting?: string; number?: string; number_label?: string };
type Group = { id: string; title: string; rules: Rule[] };

const ICONS: Record<string, React.ReactNode> = {
  booking: <CalendarHeart />, manage: <CalendarCog />, info: <Sparkles />, people: <MessagesSquare />, handoff: <HandHelping />, guards: <ShieldCheck />,
};
const HINTS: Record<string, string> = {
  booking: tx("Как AI собирает и оформляет новую бронь"),
  manage: tx("Что клиент может сделать со своей бронью прямо в чате"),
  info: tx("Ответы, которые считает система, а не модель"),
  people: tx("Тон и границы общения"),
  handoff: tx("Когда диалог всегда уходит живому менеджеру"),
  guards: tx("Последняя проверка перед отправкой ответа клиенту"),
};

export default function BrainPage() {
  const book = useGet<Group[]>(["brain-rulebook"], "/settings/brain/rulebook");
  const f = useSettingsForm<any>("/settings/brain", "s-brain");
  const nav = useNavigate();
  if (!f.form || !book.data) return <Loading rows={6} />;
  const b = f.form;
  const total = book.data.reduce((n, g) => n + g.rules.length, 0);
  const toggles = book.data.flatMap((g) => g.rules.filter((r) => r.setting).map((r) => r.setting!));
  const onCount = toggles.filter((k) => b[k] !== false).length;
  return (
    <div className="grid gap-3" data-testid="brain-page">
      <Pane className="flex flex-wrap items-center justify-between gap-3 !py-3.5" testId="brain-summary">
        <div className="min-w-0">
          <h2 className="text-[15px] font-bold tracking-[-0.015em]">{tx("Мозг администратора")}</h2>
          <p className="cb-muted text-[12.5px] leading-snug">{tx("Модель только понимает сообщение. Места, суммы, отмены и переносы решают правила ниже — их нельзя «уговорить».")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Chip tone="sea" testId="brain-rules-count">{tx("{0} ситуаций", [total])}</Chip>
          <Chip tone="up" dot testId="brain-on-count">{tx("{0} из {1} включено", [onCount, toggles.length])}</Chip>
          <Btn size="sm" variant="glass" onClick={() => nav("/test-chat")} testId="brain-open-test-chat"><FlaskConical size={14} />{tx("Проверить в тестовом чате")}</Btn>
        </div>
      </Pane>
      {book.data.map((g, gi) => (
        <Pane key={g.id} delay={gi * 0.04} testId={`brain-group-${g.id}`}>
          <PaneHead icon={ICONS[g.id]} title={g.title} hint={HINTS[g.id]} right={<span className="cb-faint text-[12px]">{g.rules.length}</span>} />
          <Stagger as="div" className="grid gap-2 md:grid-cols-2">
            {g.rules.map((r, i) => {
              const on = r.setting ? b[r.setting] !== false : true;
              const id = `${g.id}-${i}`;
              return (
                <StaggerItem as="div" i={i} key={id} className={`cb-rule ${on ? "" : "is-off"}`} testId={`brain-rule-${id}`}>
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <b className="text-[13.5px] font-semibold leading-snug">{r.title}</b>
                      <p className="cb-muted mt-0.5 text-[12.5px] leading-snug">{r.does}</p>
                    </div>
                    {r.setting ? <Switch on={on} onChange={(v) => f.set({ [r.setting!]: v })} label={r.title} testId={`brain-toggle-${r.setting}`} />
                      : <Chip tone="ink" testId={`brain-always-${id}`}>{tx("всегда")}</Chip>}
                  </div>
                  {(r.examples?.length || r.number) && (
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex min-w-0 flex-wrap gap-1.5">{(r.examples || []).map((e, ei) => <span key={`${e}-${ei}`} className="cb-quote" title={e}>«{e}»</span>)}</div>
                      {r.number && (
                        <label className="flex flex-none items-center gap-2 text-[12px]">
                          <span className="cb-faint">{r.number_label}</span>
                          <input className="cb-input !h-8 !w-[72px] !px-2 text-center" type="number" min={0} disabled={!on}
                            value={b[r.number] ?? 0} onChange={(e) => f.set({ [r.number!]: Math.max(0, Number(e.target.value) || 0) })} data-testid={`brain-num-${r.number}`} />
                        </label>
                      )}
                    </div>
                  )}
                </StaggerItem>
              );
            })}
          </Stagger>
        </Pane>
      ))}
      <p className="cb-faint px-1 text-[12px]">{tx("0 в числовом поле — без ограничения. Тексты ответов меняются в «Ответах и сценариях», темы обязательной передачи — в «Рисках и передаче».")}</p>
      <SaveBar dirty={f.dirty} saving={f.saving} onSave={() => f.save()} onReset={f.reset} savedAt={f.savedAt} />
    </div>
  );
}
