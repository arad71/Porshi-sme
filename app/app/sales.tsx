import { router } from 'expo-router';

import { api, Sale } from '../src/api';
import { useI18n } from '../src/i18n';
import { Card, colors, Empty, Row, Screen, useLoad } from '../src/ui';

export default function Sales() {
  const { t, money } = useI18n();
  const [sales] = useLoad(() => api.get<Sale[]>('/sales?limit=200'));
  return (
    <Screen>
      <Card>
        {(sales ?? []).length === 0 ? <Empty /> : sales!.map((s) => (
          <Row key={s.id} left={s.invoice_no} sub={`${s.sale_date} · ${s.items.length} items`}
            right={money(s.total)} rightColor={Number(s.due) > 0 ? colors.danger : undefined}
            onPress={() => router.push(`/sale/${s.id}`)} />
        ))}
      </Card>
    </Screen>
  );
}
