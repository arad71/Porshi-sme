import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';

import { Product } from '../../src/api';
import { cachedGet } from '../../src/offline';
import { useI18n } from '../../src/i18n';
import { Button, Card, Chips, colors, Empty, Field, Row, Screen, useLoad } from '../../src/ui';

export default function Products() {
  const { t, money, num } = useI18n();
  const params = useLocalSearchParams<{ low?: string }>();
  const [filter, setFilter] = useState<'all' | 'low'>(params.low ? 'low' : 'all');
  const [q, setQ] = useState('');
  const [products] = useLoad(() => cachedGet<Product[]>(`/products${filter === 'low' ? '?low_stock=true' : ''}`), [filter]);
  const list = (products ?? []).filter((p) => !q || p.name.toLowerCase().includes(q.toLowerCase()) || p.sku?.includes(q));

  return (
    <Screen>
      <Button title={`+ ${t.newProduct}`} onPress={() => router.push('/product-form')} />
      <Card>
        <Field label="" placeholder={t.search} value={q} onChangeText={setQ} />
        <Chips value={filter} onChange={setFilter}
          options={[{ value: 'all', label: t.products }, { value: 'low', label: `⚠ ${t.lowStock}` }]} />
        {list.length === 0 ? <Empty /> : list.map((p) => {
          const low = Number(p.stock_qty) <= Number(p.low_stock_threshold);
          return (
            <Row key={p.id} left={p.name}
              sub={`${t.stock}: ${num(p.stock_qty)} ${p.unit}${p.sku ? ` · ${p.sku}` : ''}`}
              right={money(p.sale_price)} rightColor={low ? colors.danger : undefined}
              onPress={() => router.push(`/product-form?id=${p.id}`)} />
          );
        })}
      </Card>
    </Screen>
  );
}
