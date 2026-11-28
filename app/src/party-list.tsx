import { router } from 'expo-router';
import { useState } from 'react';

import { Party } from './api';
import { cachedGet } from './offline';
import { useI18n } from './i18n';
import { sendAutoReminder } from './sms';
import { Button, Card, Chips, colors, confirm, Empty, Field, notify, Row, Screen, useErrorMessage, useLoad } from './ui';

export function PartyList({ type }: { type: 'customers' | 'suppliers' }) {
  const { t, money, num } = useI18n();
  const err = useErrorMessage();
  const [q, setQ] = useState('');
  const [onlyDue, setOnlyDue] = useState<'all' | 'due'>('all');
  const [list] = useLoad(() => cachedGet<Party[]>(`/${type}${onlyDue === 'due' ? '?with_balance=true' : ''}`), [type, onlyDue]);
  const items = (list ?? []).filter((c) => !q || c.name.toLowerCase().includes(q.toLowerCase()) || c.phone?.includes(q));
  const total = items.reduce((sum, c) => sum + Math.max(0, Number(c.balance)), 0);

  return (
    <Screen>
      <Button title={`+ ${type === 'customers' ? t.newCustomer : t.newSupplier}`}
        onPress={() => router.push(`/party-form?type=${type}`)} />
      {type === 'customers' && (
        <Button variant="outline" title={`✉ ${t.remindAll}`} onPress={async () => {
          if (!(await confirm(t.remindAllConfirm, t.smsAuto, t.cancel))) return;
          try {
            await sendAutoReminder('/customers/remind-all',
              { sent: t.smsSent, skipped: t.smsSkipped, failed: t.smsFailed, left: t.smsLeft }, num);
          } catch (e) { notify(err(e)); }
        }} />
      )}
      <Card>
        <Field label="" placeholder={t.search} value={q} onChangeText={setQ} />
        <Chips value={onlyDue} onChange={setOnlyDue}
          options={[{ value: 'all', label: type === 'customers' ? t.customers : t.suppliers }, { value: 'due', label: t.balance }]} />
        <Row left={type === 'customers' ? t.receivables : t.payables} right={money(total)} rightColor={colors.warn} />
        {items.length === 0 ? <Empty /> : items.map((c) => (
          <Row key={c.id} left={c.name} sub={c.phone ?? undefined}
            right={money(c.balance)} rightColor={Number(c.balance) > 0 ? colors.danger : colors.muted}
            onPress={() => router.push(`/${type === 'customers' ? 'customer' : 'supplier'}/${c.id}`)} />
        ))}
      </Card>
    </Screen>
  );
}

