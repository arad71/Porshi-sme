import { router, Stack, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { api, Product } from '../src/api';
import { parseNum, useI18n } from '../src/i18n';
import { Button, Card, Chips, Field, Muted, notify, Screen, Toggle, useErrorMessage } from '../src/ui';

const UNITS = ['pcs', 'kg', 'litre', 'metre', 'feet', 'box', 'bag', 'dozen'];

export default function ProductForm() {
  const { t, num } = useI18n();
  const err = useErrorMessage();
  const { id } = useLocalSearchParams<{ id?: string }>();
  const [f, setF] = useState({ name: '', sku: '', unit: 'pcs', cost_price: '', sale_price: '', stock_qty: '', low_stock_threshold: '' });
  const [stock, setStock] = useState<number | null>(null);
  const [online, setOnline] = useState(true);
  const [adjust, setAdjust] = useState('');
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (v: string) => setF((x) => ({ ...x, [k]: v }));

  useEffect(() => {
    if (!id) return;
    api.get<Product[]>('/products').then((ps) => {
      const p = ps.find((x) => String(x.id) === id);
      if (!p) return;
      setStock(Number(p.stock_qty));
      setOnline(p.show_online !== false);
      setF({
        name: p.name, sku: p.sku ?? '', unit: p.unit, cost_price: String(Number(p.cost_price)),
        sale_price: String(Number(p.sale_price)), stock_qty: '', low_stock_threshold: String(Number(p.low_stock_threshold)),
      });
    });
  }, [id]);

  const body = () => ({
    name: f.name.trim(), sku: f.sku || null, unit: f.unit, cost_price: parseNum(f.cost_price),
    sale_price: parseNum(f.sale_price), stock_qty: parseNum(f.stock_qty), low_stock_threshold: parseNum(f.low_stock_threshold),
    show_online: online,
  });

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await fn();
      router.back();
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  const save = () => {
    if (!f.name.trim()) return notify(t.required);
    run(() => (id ? api.put(`/products/${id}`, body()) : api.post('/products', body())));
  };

  return (
    <Screen>
      <Stack.Screen options={{ title: id ? t.editProduct : t.newProduct }} />
      <Card>
        <Field label={`${t.name} *`} value={f.name} onChangeText={set('name')} autoFocus={!id} />
        <Field label={t.sku} value={f.sku} onChangeText={set('sku')} />
        <Muted>{t.unit}</Muted>
        <Chips value={f.unit} onChange={set('unit')} options={UNITS.map((u) => ({ value: u, label: u }))} />
        <View style={{ flexDirection: 'row', gap: 10 }}>
          <View style={{ flex: 1 }}><Field label={t.costPrice} value={f.cost_price} onChangeText={set('cost_price')} keyboardType="decimal-pad" /></View>
          <View style={{ flex: 1 }}><Field label={t.salePrice} value={f.sale_price} onChangeText={set('sale_price')} keyboardType="decimal-pad" /></View>
        </View>
        {!id && <Field label={t.openingStock} value={f.stock_qty} onChangeText={set('stock_qty')} keyboardType="decimal-pad" />}
        <Field label={t.lowStockAlert} value={f.low_stock_threshold} onChangeText={set('low_stock_threshold')} keyboardType="decimal-pad" />
        <Toggle label={t.showOnline} value={online} onChange={setOnline} />
        <Button title={t.save} onPress={save} loading={busy} />
      </Card>
      {id && (
        <Card>
          <Muted>{t.stock}: {num(stock)} {f.unit}</Muted>
          <Field label="± (e.g. 5 or -2)" value={adjust} onChangeText={setAdjust} keyboardType="numbers-and-punctuation" />
          <Button variant="outline" title={t.save} disabled={!adjust}
            onPress={() => run(() => api.post(`/products/${id}/adjust`, { delta: parseNum(adjust) }))} />
          <View style={{ height: 12 }} />
          <Button variant="danger" title={t.delete} onPress={() => run(() => api.del(`/products/${id}`))} />
        </Card>
      )}
    </Screen>
  );
}
