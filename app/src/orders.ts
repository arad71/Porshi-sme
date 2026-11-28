import { Order } from './api';
import { useI18n } from './i18n';
import { colors } from './ui';

export function statusLabel(t: ReturnType<typeof useI18n>['t'], st: Order['status']) {
  return { new: t.statusNew, accepted: t.statusAccepted, rejected: t.statusRejected, completed: t.statusCompleted }[st];
}
export const statusColor = (st: Order['status']) =>
  st === 'new' ? colors.warn : st === 'rejected' ? colors.danger : st === 'completed' ? colors.muted : colors.primary;
