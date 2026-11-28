import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { api, ApiError, Order, Party, Product, Sale } from '../../src/api';
import { CartLines, ProductPicker, useCart } from '../../src/cart';
import { parseNum, useI18n } from '../../src/i18n';
import { cachedGet, localDate, newClientRef, SaleBody, useSync } from '../../src/offline';
import { SyncBanner } from '../../src/sync-banner';
import { Button, Card, colors, Field, H, notify, Row, s, Screen, useErrorMessage, useLoad } from '../../src/ui';

export default function Sell() {
  const { t, money } = useI18n();
  const err = useErrorMessage();
  const cart = useCart((p) => Number(p.sale_price));
  const { enqueueSale } = useSync();
  const [customers] = useLoad(() => cachedGet<Party[]>('/customers'));
  const [customer, setCustomer] = useState<Party | null>(null);
  const [picking, setPicking] = useState(false);
  const [cq, setCq] = useState('');
  const [discount, setDiscount] = useState('');
  const [paid, setPaid] = useState('');
  const [busy, setBusy] = useState(false);
  const [pickerKey, setPickerKey] = useState(0); // remount picker so stock figures refresh after a sale
  const [fromOrder, setFromOrder] = useState<Order | null>(null);
  const params = useLocalSearchParams<{ order?: string }>();
  const { num } = useI18n();

  // "Make sale from this order": fill the cart and customer from an online order
  useEffect(() => {
    if (!params.order) return;
    (async () => {
      const o = await api.get<Order>(`/orders/${params.order}`);
      const products = await cachedGet<Product[]>('/products');
      cart.fill(o.items.flatMap((i) => {
        const product = products.find((p) => p.id === i.product_id);
        return product ? [{ product, qty: String(Number(i.qty)), price: String(Number(i.unit_price)) }] : [];
      }));
      const list = await cachedGet<Party[]>('/customers');
      const last10 = o.phone.replace(/\D/g, '').slice(-10);
      let c = list.find((x) => x.phone && x.phone.replace(/\D/g, '').endsWith(last10));
      if (!c) c = await api.post<Party>('/customers', { name: o.customer_name, phone: o.phone, address: o.address });
      setCustomer(c);
      setFromOrder(o);
      router.setParams({ order: undefined });
    })().catch((e) => notify(err(e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.order]);

  const total = Math.max(0, cart.total - parseNum(discount));
  const paidNum = paid === '' ? total : parseNum(paid);
  const due = Math.max(0, total - paidNum);

  const submit = async () => {
    const items = cart.payload();
    if (items.length === 0) return notify(t.emptyCart);
    if (due > 0 && !customer) return notify(t.chooseCustomer);
    setBusy(true);
    const reset = () => { cart.clear(); setDiscount(''); setPaid(''); setCustomer(null); setFromOrder(null); setPickerKey((k) => k + 1); };
    // client_ref lets the server ignore duplicates if this request is retried later from the offline queue
    const body: SaleBody = {
      client_ref: newClientRef(), customer_id: customer?.id ?? null, sale_date: localDate(), order_id: fromOrder?.id ?? null,
      items, discount: parseNum(discount), paid: paid === '' ? null : Math.round(paidNum * 100) / 100,
    };
    try {
      const sale = await api.post<Sale>('/sales', body);
      reset();
      router.push(`/sale/${sale.id}`);
    } catch (e) {
      if (e instanceof ApiError && e.status === 0) {
        await enqueueSale(body, total, customer);
        reset();
        notify(t.savedOffline);
      } else {
        notify(err(e));
      }
    } finally {
      setBusy(false);
    }
  };

  const matches = (customers ?? []).filter((c) => !cq || c.name.toLowerCase().includes(cq.toLowerCase()) || c.phone?.includes(cq));

  return (
    <Screen>
      <SyncBanner />
      {fromOrder && (
        <Card style={{ backgroundColor: colors.primarySoft }}>
          <Row left={`🛍 ${t.fromOrder} #${num(fromOrder.order_no)} · ${fromOrder.customer_name}`} sub={t.checkTip} right="✕"
            onPress={() => { cart.clear(); setCustomer(null); setFromOrder(null); }} />
        </Card>
      )}
      <ProductPicker key={pickerKey} onPick={cart.add} />
      <Card>
        <H>{t.cart}</H>
        <CartLines cart={cart} priceLabel={t.salePrice} />
        <Row left={t.subtotal} right={money(cart.total)} />
        <View style={{ flexDirection: 'row', gap: 10, marginTop: 12 }}>
          <View style={{ flex: 1 }}><Field label={t.discount} value={discount} onChangeText={setDiscount} keyboardType="decimal-pad" placeholder="0" /></View>
          <View style={{ flex: 1 }}><Field label={t.paid} value={paid} onChangeText={setPaid} keyboardType="decimal-pad" placeholder={String(total)} /></View>
        </View>

        <Text style={s.label}>{t.customer}</Text>
        <Pressable onPress={() => setPicking(!picking)} style={[s.input, { marginBottom: 8 }]}>
          <Text style={{ color: customer ? colors.text : colors.muted, fontSize: 16 }}>{customer ? customer.name : t.walkIn}</Text>
        </Pressable>
        {picking && (
          <View style={{ marginBottom: 8 }}>
            <Field label="" placeholder={t.search} value={cq} onChangeText={setCq} />
            <Row left={t.walkIn} onPress={() => { setCustomer(null); setPicking(false); }} />
            {matches.slice(0, 8).map((c) => (
              <Row key={c.id} left={c.name} sub={c.phone ?? undefined} right={Number(c.balance) > 0 ? money(c.balance) : undefined}
                onPress={() => { setCustomer(c); setPicking(false); }} />
            ))}
            <Button small variant="outline" title={`+ ${t.newCustomer}`} onPress={() => router.push('/party-form?type=customers')} />
          </View>
        )}

        <Row left={t.total} right={money(total)} />
        {due > 0 && <Row left={t.due} right={money(due)} rightColor={colors.danger} />}
        <View style={{ marginTop: 12 }}>
          <Button title={t.completeSale} onPress={submit} loading={busy} />
        </View>
      </Card>
    </Screen>
  );
}
