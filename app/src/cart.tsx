import { useMemo, useState } from 'react';
import { Pressable, Text, TextInput, View } from 'react-native';

import { Product } from './api';
import { cachedGet } from './offline';
import { parseNum, useI18n } from './i18n';
import { Card, colors, Empty, Field, s, useLoad } from './ui';

export interface Line { product: Product; qty: string; price: string }

export function useCart(priceOf: (p: Product) => number) {
  const [lines, setLines] = useState<Line[]>([]);
  const add = (p: Product) =>
    setLines((ls) => {
      const i = ls.findIndex((l) => l.product.id === p.id);
      if (i >= 0) {
        const copy = [...ls];
        copy[i] = { ...copy[i], qty: String(parseNum(copy[i].qty) + 1) };
        return copy;
      }
      return [...ls, { product: p, qty: '1', price: String(priceOf(p)) }];
    });
  const update = (id: number, patch: Partial<Line>) =>
    setLines((ls) => ls.map((l) => (l.product.id === id ? { ...l, ...patch } : l)));
  const remove = (id: number) => setLines((ls) => ls.filter((l) => l.product.id !== id));
  const total = useMemo(() => lines.reduce((sum, l) => sum + parseNum(l.qty) * parseNum(l.price), 0), [lines]);
  const payload = () =>
    lines.filter((l) => parseNum(l.qty) > 0).map((l) => ({ product_id: l.product.id, qty: parseNum(l.qty), price: parseNum(l.price) }));
  return { lines, add, update, remove, total, payload, clear: () => setLines([]), fill: (ls: Line[]) => setLines(ls) };
}

export function ProductPicker({ onPick }: { onPick: (p: Product) => void }) {
  const { t, num, money } = useI18n();
  const [q, setQ] = useState('');
  const [products] = useLoad(() => cachedGet<Product[]>('/products'));
  const filtered = (products ?? []).filter((p) => !q || p.name.toLowerCase().includes(q.toLowerCase()) || p.sku?.includes(q));
  return (
    <Card>
      <Field label={t.products} placeholder={t.search} value={q} onChangeText={setQ} />
      {filtered.length === 0 ? <Empty /> : (
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
          {filtered.slice(0, 40).map((p) => {
            const low = Number(p.stock_qty) <= Number(p.low_stock_threshold);
            return (
              <Pressable key={p.id} onPress={() => onPick(p)}
                style={({ pressed }) => [{
                  borderWidth: 1, borderColor: colors.border, borderRadius: 10, padding: 10,
                  minWidth: 140, flexGrow: 1, flexBasis: '30%', backgroundColor: pressed ? colors.primarySoft : '#fff',
                }]}>
                <Text style={{ fontWeight: '700', color: colors.text }}>{p.name}</Text>
                <Text style={s.muted}>{money(p.sale_price)}</Text>
                <Text style={{ fontSize: 12, color: low ? colors.danger : colors.muted }}>
                  {t.stock}: {num(p.stock_qty)} {p.unit}
                </Text>
              </Pressable>
            );
          })}
        </View>
      )}
    </Card>
  );
}

export function CartLines({ cart, priceLabel }: { cart: ReturnType<typeof useCart>; priceLabel: string }) {
  const { t, money } = useI18n();
  if (cart.lines.length === 0) return <Text style={[s.muted, { paddingVertical: 8 }]}>{t.emptyCart}</Text>;
  return (
    <View>
      {cart.lines.map((l) => (
        <View key={l.product.id} style={[s.row, { flexWrap: 'wrap' }]}>
          <View style={{ flex: 1, minWidth: 120 }}>
            <Text style={s.rowTitle}>{l.product.name}</Text>
            <Text style={s.muted}>{money(parseNum(l.qty) * parseNum(l.price))}</Text>
          </View>
          <View style={{ width: 80 }}>
            <Text style={s.muted}>{t.qty} ({l.product.unit})</Text>
            <TextInput style={s.input} keyboardType="decimal-pad" value={l.qty}
              onChangeText={(v) => cart.update(l.product.id, { qty: v })} />
          </View>
          <View style={{ width: 100 }}>
            <Text style={s.muted}>{priceLabel}</Text>
            <TextInput style={s.input} keyboardType="decimal-pad" value={l.price}
              onChangeText={(v) => cart.update(l.product.id, { price: v })} />
          </View>
          <Pressable onPress={() => cart.remove(l.product.id)} hitSlop={10}>
            <Text style={{ color: colors.danger, fontSize: 22, paddingHorizontal: 6 }}>×</Text>
          </Pressable>
        </View>
      ))}
    </View>
  );
}
