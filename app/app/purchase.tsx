import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { api, Party } from '../src/api';
import { CartLines, ProductPicker, useCart } from '../src/cart';
import { parseNum, useI18n } from '../src/i18n';
import { Button, Card, Chips, colors, Field, H, notify, Row, Screen, useErrorMessage, useLoad } from '../src/ui';

export default function NewPurchase() {
  const { t, money } = useI18n();
  const err = useErrorMessage();
  const cart = useCart((p) => Number(p.cost_price));
  const [suppliers] = useLoad(() => api.get<Party[]>('/suppliers'));
  const [supplierId, setSupplierId] = useState<string>('none');
  const [paid, setPaid] = useState('');
  const [busy, setBusy] = useState(false);
  const paidNum = paid === '' ? cart.total : parseNum(paid);
  const due = Math.max(0, cart.total - paidNum);

  const save = async () => {
    const items = cart.payload();
    if (items.length === 0) return notify(t.emptyCart);
    if (due > 0 && supplierId === 'none') return notify(t.supplier);
    setBusy(true);
    try {
      await api.post('/purchases', { supplier_id: supplierId === 'none' ? null : Number(supplierId), items, paid: paid === '' ? null : Math.round(paidNum * 100) / 100 });
      router.back();
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  const options = [{ value: 'none', label: t.noSupplier }, ...(suppliers ?? []).map((s) => ({ value: String(s.id), label: s.name }))];
  return (
    <Screen>
      <ProductPicker onPick={cart.add} />
      <Card>
        <H>{t.cart}</H>
        <CartLines cart={cart} priceLabel={t.unitCost} />
        <Row left={t.total} right={money(cart.total)} />
        <View style={{ height: 12 }} />
        <H>{t.supplier}</H>
        <Chips value={supplierId} onChange={setSupplierId} options={options} />
        <Button small variant="outline" title={`+ ${t.newSupplier}`} onPress={() => router.push('/party-form?type=suppliers')} />
        <View style={{ height: 12 }} />
        <Field label={t.paid} value={paid} onChangeText={setPaid} keyboardType="decimal-pad" placeholder={String(cart.total)} />
        {due > 0 && <Row left={t.due} right={money(due)} rightColor={colors.danger} />}
        <View style={{ height: 12 }} />
        <Button title={t.savePurchase} onPress={save} loading={busy} />
      </Card>
    </Screen>
  );
}
