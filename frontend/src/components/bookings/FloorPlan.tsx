import { useState } from "react";
import { motion } from "framer-motion";
import { Armchair, Crown, Gamepad2, LayoutGrid, Monitor } from "lucide-react";
import { Btn, Chip, EXPO, Loading, Pane, PaneHead } from "@/components/corbel/ui";
import { useGet } from "@/lib/api";
import { tx } from "@/lib/i18n";

type Brief = { id: string; status: string; quantity: number; start: string; end: string; who: string; code: string; late_eta?: string };
type Zone = { category_id: string; name: string; kind: string; capacity: number; confirmed: number; pending: number; used: number; free: number;
  overbooked: number; bookings: Brief[]; next: Brief[]; frees_at: string | null };
type Floor = { at: string; now: string; categories: Zone[]; capacity: number; used: number };

const STEPS = Array.from({ length: 48 }, (_, i) => `${String(Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`);
const hm = (s?: string | null) => (s ? s.slice(11, 16) : "");
const zoneIcon = (z: Zone) => (z.kind === "console" ? <Gamepad2 /> : /vip/i.test(z.name) ? <Crown /> : z.kind === "room" ? <Armchair /> : <Monitor />);

/** Seats of a zone in booking order: every seat knows which booking holds it. */
function seatsOf(z: Zone): { state: "confirmed" | "pending" | "free"; b?: Brief }[] {
  const out: { state: "confirmed" | "pending" | "free"; b?: Brief }[] = [];
  const order = [...z.bookings].sort((a, b) => (a.status === b.status ? a.start.localeCompare(b.start) : a.status === "confirmed" ? -1 : 1));
  for (const b of order) for (let i = 0; i < b.quantity && out.length < z.capacity; i++) out.push({ state: b.status === "confirmed" ? "confirmed" : "pending", b });
  while (out.length < z.capacity) out.push({ state: "free" });
  return out;
}

function ZoneCard({ z, i, onOpen }: { z: Zone; i: number; onOpen?: (id: string) => void }) {
  const pct = z.capacity ? Math.min(100, (z.used / z.capacity) * 100) : 0;
  const full = z.capacity > 0 && z.free === 0;
  const seats = seatsOf(z);
  const big = z.capacity > 12;
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, ease: EXPO, delay: i * 0.05 }}
      className="cb-zone grid content-start gap-3 rounded-[18px] bg-[var(--cb-surface-2)] p-3.5 shadow-[inset_0_0_0_1px_var(--cb-line)]" data-testid={`floor-zone-${z.category_id}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <span className="cb-ico !h-8 !w-8 flex-none [&>svg]:!h-4 [&>svg]:!w-4">{zoneIcon(z)}</span>
          <div className="min-w-0">
            <b className="block truncate text-[13.5px] font-semibold">{z.name}</b>
            <span className="cb-faint block text-[11.5px]">{z.kind === "console" ? tx("приставок: {0}", [z.capacity]) : tx("мест: {0}", [z.capacity])}</span>
          </div>
        </div>
        <div className="text-right">
          <b className="block text-[22px] font-bold leading-none tracking-[-0.03em]" data-testid={`floor-count-${z.category_id}`}>{z.used}<span className="cb-faint text-[15px] font-semibold">/{z.capacity}</span></b>
          {full ? <Chip tone="down">{tx("всё занято")}</Chip> : <span className="cb-muted text-[11.5px]">{tx("свободно {0}", [z.free])}</span>}
        </div>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-[var(--cb-well)]">
        <motion.div className="h-full rounded-full bg-[var(--cb-pill)]" initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 0.9, ease: EXPO, delay: 0.1 + i * 0.05 }} />
      </div>
      <div className={`flex flex-wrap ${big ? "gap-1" : "gap-1.5"}`} data-testid={`floor-seats-${z.category_id}`}>
        {seats.map((s, k) => {
          const title = s.b ? `${k + 1} · ${s.b.who || tx("Гость")} · ${hm(s.b.start)}–${hm(s.b.end)}${s.state === "pending" ? ` · ${tx("ждёт подтверждения")}` : ""}` : tx("Место {0} свободно", [k + 1]);
          return (
            <button key={k} type="button" title={title} aria-label={title} disabled={!s.b} onClick={() => s.b && onOpen?.(s.b.id)}
              className={`cb-seat is-${s.state} ${z.kind === "console" ? "is-console" : ""} ${big ? "is-small" : ""}`} data-testid={`seat-${z.category_id}-${k}`}>
              {z.kind === "console" ? <Gamepad2 size={15} /> : <span>{k + 1}</span>}
            </button>
          );
        })}
      </div>
      <div className="grid gap-1 text-[11.5px]">
        {z.pending > 0 && <span className="flex items-center gap-1.5"><i className="cb-seat-dot is-pending" />{tx("ждут подтверждения: {0}", [z.pending])}</span>}
        {z.frees_at && <span className="cb-muted">{tx("ближайшее освобождение — {0}", [hm(z.frees_at)])}</span>}
        {z.next.length > 0 && <span className="cb-muted truncate">{tx("скоро придут: {0}", [z.next.slice(0, 3).map((b) => `${hm(b.start)} × ${b.quantity}`).join(", ")])}</span>}
        {z.overbooked > 0 && <span className="font-semibold text-[var(--cb-down)]">{tx("перебронь: {0}", [z.overbooked])}</span>}
      </div>
    </motion.div>
  );
}

/** Hall planner: live seat map of every zone, at club time «now» or at any chosen moment. */
export default function FloorPlan({ date, clubNow, onOpen, compact = false }: { date?: string; clubNow?: string; onOpen?: (id: string) => void; compact?: boolean }) {
  const [time, setTime] = useState("");
  const at = date && time ? `${date}T${time}` : "";
  const q = useGet<Floor>(["floor", at], `/bookings/floor${at ? `?at=${at}` : ""}`, { refetchInterval: at ? 30000 : 15000 });
  const d = q.data;
  const live = !at;
  const pct = d && d.capacity ? Math.round((d.used / d.capacity) * 100) : 0;
  return (
    <Pane testId="floor-plan" delay={0.02}>
      <PaneHead icon={<LayoutGrid />} title={tx("Планировщик зала")}
        hint={live ? tx("Кто сидит сейчас · время клуба {0}", [hm(d?.now)]) : tx("Загрузка на {0} {1}", [at.slice(8, 10) + "." + at.slice(5, 7), time])}
        right={
          <div className="flex flex-wrap items-center gap-1.5">
            {d && <Chip tone="ink" testId="floor-total">{tx("{0}/{1} · {2}%", [d.used, d.capacity, pct])}</Chip>}
            {!compact && date && (
              <>
                <select className="cb-input cb-select !h-8 !w-auto tabular-nums text-[12.5px]" value={time} onChange={(e) => setTime(e.target.value)} data-testid="floor-time" aria-label={tx("Время")}>
                  <option value="">{tx("Сейчас")}</option>
                  {STEPS.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
                {!live && <Btn size="sm" variant="ghost" onClick={() => setTime("")} testId="floor-now">{tx("Сейчас")}</Btn>}
              </>
            )}
          </div>
        } />
      {q.isLoading || !d ? <Loading rows={2} /> : (
        <>
          <div className={`grid gap-2.5 ${compact ? "" : "md:grid-cols-2 xl:grid-cols-3"}`}>
            {d.categories.map((z, i) => <ZoneCard key={z.category_id} z={z} i={i} onOpen={onOpen} />)}
          </div>
          <div className="cb-faint mt-2.5 flex flex-wrap items-center gap-3 text-[11.5px]" data-testid="floor-legend">
            <span className="flex items-center gap-1.5"><i className="cb-seat-dot is-confirmed" />{tx("подтверждено")}</span>
            <span className="flex items-center gap-1.5"><i className="cb-seat-dot is-pending" />{tx("ждёт подтверждения (место держим)")}</span>
            <span className="flex items-center gap-1.5"><i className="cb-seat-dot is-free" />{tx("свободно")}</span>
            {clubNow && !live && <span>{tx("Нажмите «Сейчас», чтобы вернуться к живой загрузке")}</span>}
          </div>
        </>
      )}
    </Pane>
  );
}
