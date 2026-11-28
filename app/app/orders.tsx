import { router } from 'expo-router';
import { useState } from 'react';

import { api, Order } from '../src/api';
import { useI18n } from '../src/i18n';
import { statusColor, statusLabel } from '../src/orders';
import { Card, Chips, Empty, Row, Screen, useLoad } from '../src/ui';

type Filter = 'open' | 'completed' | 'all';


export default function Orders() {
  const { t, money, num } = useI18n();
  const [filter, setFilter] = useState<Filter>('open');
  const q = filter === 'open' ? '?status=new,accepted' : filter === 'completed' ? '?status=completed,rejected' : '';
  const [orders] = useLoad(() => api.get<Order[]>(`/orders${q}`), [filter]);

  return (
    <Screen>
      <Chips value={filter} onChange={setFilter} options={[
        { value: 'open', label: `${t.statusNew} / ${t.statusAccepted}` },
        { value: 'completed', label: `${t.statusCompleted} / ${t.statusRejected}` },
        { value: 'all', label: t.all },
      ]} />
      <Card>
        {(orders ?? []).length === 0 ? <Empty /> : orders!.map((o) => (
          <Row key={o.id} left={`#${num(o.order_no)} · ${o.customer_name}`}
            sub={`${statusLabel(t, o.status)} · ${o.created_at.slice(0, 16).replace('T', ' ')} · ${o.phone}`}
            right={money(o.total)} rightColor={statusColor(o.status)}
            onPress={() => router.push(`/order/${o.id}`)} />
        ))}
      </Card>
    </Screen>
  );
}
