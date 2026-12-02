import { useState } from "react";
import { toast } from "sonner";
import { ScrollText, Users } from "lucide-react";
import { Chip, Empty, Loading, Pane, PaneHead, PillTabs, Stagger, StaggerItem } from "@/components/corbel/ui";
import { errText, fmtDateTime, useGet, useSend } from "@/lib/api";

import { tx } from "@/lib/i18n";
const GROUPS = [{ id: "all", label: tx("Все") }, { id: "settings", label: tx("Настройки") }, { id: "booking", label: tx("Брони") }, { id: "conversation", label: tx("Диалоги") }, { id: "integration", label: tx("Интеграции") }, { id: "knowledge", label: tx("База знаний") }];

export function AuditPage() {
  const [g, setG] = useState("all");
  const q = useGet<any[]>(["audit", g], `/audit?kind=${g === "all" ? "" : g}`, { refetchInterval: 20000 });
  return (
    <Pane testId="audit-page">
      <PaneHead icon={<ScrollText />} title={tx("Журнал событий")} hint={tx("Изменения настроек и результаты важных операций. Секреты сюда не попадают.")} right={<PillTabs layoutId="audit-g" variant="glass" label={tx("Группа")} value={g} onSelect={setG} items={GROUPS} />} />
      {q.isLoading ? <Loading rows={5} /> : !q.data?.length ? <Empty icon={<ScrollText size={20} />} title={tx("Событий пока нет")} /> : (
        <div className="cb-scroll overflow-x-auto"><table className="cb-table min-w-[680px] text-[13px]">
          <thead><tr><th>{tx("Время")}</th><th>{tx("Событие")}</th><th>{tx("Кто")}</th><th>{tx("Тип")}</th></tr></thead>
          <Stagger as="tbody">{q.data.map((e) => (
            <StaggerItem as="tr" key={e.id} testId="audit-row"><td className="cb-muted whitespace-nowrap">{fmtDateTime(e.created_at)}</td><td>{e.summary}</td><td className="cb-muted">{e.actor}</td><td><Chip tone={e.level === "error" ? "down" : e.level === "warn" ? "warn" : ""}>{e.kind}</Chip></td></StaggerItem>
          ))}</Stagger>
        </table></div>
      )}
    </Pane>
  );
}

const ROLE_RU: Record<string, string> = { admin: tx("Администратор"), manager: tx("Менеджер"), pending: tx("Без доступа") };

export function UsersPage() {
  const q = useGet<any>(["users"], "/users");
  const send = useSend([["users"]]);
  const change = async (id: string, role: string) => { try { await send.mutateAsync({ method: "patch", url: `/users/${id}/role`, data: { role } }); toast.success(tx("Роль обновлена")); } catch (e) { toast.error(errText(e)); } };
  return (
    <Pane testId="users-page">
      <PaneHead icon={<Users />} title={tx("Доступ к панели")} hint={tx("Администратор — все настройки. Менеджер — диалоги, брони и тестовый чат. Новые аккаунты получают доступ только после выдачи роли.")} />
      {q.isLoading ? <Loading rows={5} /> : !q.data?.users?.length ? <Empty icon={<Users size={20} />} title={tx("Нет пользователей")} /> : (
        <div className="cb-scroll overflow-x-auto"><table className="cb-table min-w-[560px] text-[13.5px]">
          <thead><tr><th>{tx("Пользователь")}</th><th>{tx("Регистрация")}</th><th>{tx("Роль")}</th></tr></thead>
          <tbody>{q.data.users.map((u: any) => (
            <tr key={u.user_id} data-testid={`user-row-${u.user_id}`}>
              <td><b className="block">{u.name || u.email}</b><span className="cb-faint text-[12px]">{u.email}</span></td>
              <td className="cb-muted">{fmtDateTime(u.created_at)}</td>
              <td><select className="cb-input cb-select !h-9 !w-[190px]" value={u.role} onChange={(e) => change(u.user_id, e.target.value)} data-testid={`user-role-${u.user_id}`} aria-label={tx("Роль")}>{q.data.roles.map((r: string) => <option key={r} value={r}>{ROLE_RU[r] || r}</option>)}</select></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
    </Pane>
  );
}
