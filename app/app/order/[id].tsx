import { router, Stack, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Linking, Text, View } from 'react-native';

import { api, Order } from '../../src/api';
import { useI18n } from '../../src/i18n';
import { Button, Card, colors, Empty, H, Muted, notify, Row, Screen, useErrorMessage, useLoad } from '../../src/ui';
import { statusColor, statusLabel } from '../../src/orders';

export default function OrderDetail() {
  const { t, money, num } = useI18n();
  const err = useErrorMessage();
  const { id } = useLocalSearchParams<{ id: string }>();
  const [order, reload] = useLoad(() => api.get<Order>(`/orders/${id}`), [id]);
  const [busy, setBusy] = useState(false);
  if (!order) return <Screen><Empty /></Screen>;

  const setStatus = async (status: 'accepted' | 'rejected') => {
    setBusy(true);
    try {
      await api.post(`/orders/${id}/status`, { status });
      reload();
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };
  const open = order.status === 'new' || order.status === 'accepted';
  const wa = `88${order.phone}`;

  return (
    <Screen>
      <Stack.Screen options={{ title: `${t.orderNo} #${num(order.order_no)}` }} />
      <Card>
        <Text style={{ color: statusColor(order.status), fontWeight: '800', marginBottom: 6 }}>{statusLabel(t, order.status)}</Text>
        <H>{order.customer_name}</H>
        <Muted>{order.phone}{order.address ? ` · ${order.address}` : ''}</Muted>
        {order.note && <Text style={{ marginTop: 8, color: colors.text }}>📝 {order.note}</Text>}
        <View style={{ flexDirection: 'row', gap: 10, marginTop: 12 }}>
          <View style={{ flex: 1 }}><Button small variant="outline" title={`📞 ${t.callCustomer}`} onPress={() => Linking.openURL(`tel:${order.phone}`)} /></View>
          <View style={{ flex: 1 }}><Button small variant="outline" title="💬 WhatsApp" onPress={() => Linking.openURL(`https://wa.me/${wa}`)} /></View>
        </View>
      </Card>
      <Card>
        {order.items.map((i, idx) => (
          <Row key={idx} left={i.product_name} sub={`${num(i.qty)} × ${money(i.unit_price)}`} right={money(i.line_total)} />
        ))}
        <Row left={t.total} right={money(order.total)} />
      </Card>
      {open && (
        <View style={{ gap: 10 }}>
          <Button title={t.makeSale} onPress={() => router.navigate({ pathname: '/sell', params: { order: String(order.id) } })} />
          {order.status === 'new' && <Button variant="outline" title={t.accept} onPress={() => setStatus('accepted')} loading={busy} />}
          <Button variant="danger" title={t.reject} onPress={() => setStatus('rejected')} loading={busy} />
        </View>
      )}
      {order.sale_id && <Button variant="outline" title={t.invoice} onPress={() => router.push(`/sale/${order.sale_id}`)} />}
    </Screen>
  );
}
