import { router, useLocalSearchParams } from 'expo-router';
import { Platform, Share, Text, View } from 'react-native';

import { api, Sale } from '../../src/api';
import { useAuth } from '../../src/auth';
import { useI18n } from '../../src/i18n';
import { memoHtml, MemoLabels, printMemo, shareMemoPdf } from '../../src/memo';
import { Button, Card, colors, Empty, notify, Row, s, Screen, useErrorMessage, useLoad } from '../../src/ui';

export default function SaleDetail() {
  const { t, money, num } = useI18n();
  const { user } = useAuth();
  const err = useErrorMessage();
  const { id } = useLocalSearchParams<{ id: string }>();
  const [sale] = useLoad(() => api.get<Sale>(`/sales/${id}`), [id]);
  if (!sale || !user) return <Screen><Empty /></Screen>;

  const labels: MemoLabels = {
    invoice: t.invoice, customer: t.customer, qty: t.qty, total: t.total, subtotal: t.subtotal,
    discount: t.discount, paid: t.paid, due: t.due, totalDueNow: t.totalDueNow, thanks: t.thanks, phone: t.phone,
  };
  const html = () => memoHtml(sale, user.business, user.phone, labels, money, num);
  const c = sale.customer;

  const text = [
    user.business.name, user.business.address, `${t.invoice}: ${sale.invoice_no} · ${sale.sale_date}`,
    c ? `${t.customer}: ${c.name}` : null, '',
    ...sale.items.map((i) => `${i.product_name} × ${num(i.qty)} = ${money(i.line_total)}`), '',
    `${t.subtotal}: ${money(sale.subtotal)}`,
    Number(sale.discount) > 0 ? `${t.discount}: ${money(sale.discount)}` : null,
    `${t.total}: ${money(sale.total)}`, `${t.paid}: ${money(sale.paid)}`,
    Number(sale.due) > 0 ? `${t.due}: ${money(sale.due)}` : null,
    c && Number(c.balance) > 0 ? `${t.totalDueNow}: ${money(c.balance)}` : null,
  ].filter((x) => x !== null && x !== undefined).join('\n');

  const shareText = async () => {
    try {
      await Share.share({ message: text });
    } catch {
      notify(text); // web without Web Share API
    }
  };
  const run = (fn: () => Promise<void>) => async () => {
    try { await fn(); } catch (e) { notify(err(e)); }
  };

  return (
    <Screen>
      <Card>
        <Text style={{ fontSize: 20, fontWeight: '800', textAlign: 'center', color: colors.text }}>{user.business.name}</Text>
        {user.business.address ? <Text style={[s.muted, { textAlign: 'center' }]}>{user.business.address}</Text> : null}
        <Text style={[s.muted, { textAlign: 'center', marginBottom: 8 }]}>{sale.invoice_no} · {sale.sale_date}</Text>
        {c && <Row left={`${t.customer}: ${c.name}`} sub={c.phone ?? undefined} onPress={() => router.push(`/customer/${c.id}`)} />}
        {sale.items.map((i, idx) => (
          <Row key={idx} left={i.product_name} sub={`${num(i.qty)} × ${money(i.unit_price)}`} right={money(i.line_total)} />
        ))}
        <Row left={t.subtotal} right={money(sale.subtotal)} />
        {Number(sale.discount) > 0 && <Row left={t.discount} right={`- ${money(sale.discount)}`} />}
        <Row left={t.total} right={money(sale.total)} />
        <Row left={t.paid} right={money(sale.paid)} />
        {Number(sale.due) > 0 && <Row left={t.due} right={money(sale.due)} rightColor={colors.danger} />}
        {c && Number(c.balance) > 0 && <Row left={t.totalDueNow} right={money(c.balance)} rightColor={colors.danger} />}
      </Card>
      <View style={{ gap: 10 }}>
        <View style={{ flexDirection: 'row', gap: 10 }}>
          <View style={{ flex: 1 }}><Button title={`🖨 ${t.print}`} onPress={run(() => printMemo(html()))} /></View>
          {Platform.OS !== 'web' && (
            <View style={{ flex: 1 }}>
              <Button title={t.pdf} onPress={run(() => shareMemoPdf(html(), sale.invoice_no, sale.items.length))} />
            </View>
          )}
        </View>
        <Button title={t.share} variant="outline" onPress={shareText} />
        <Button title={t.newSale} variant="outline" onPress={() => router.navigate('/sell')} />
      </View>
    </Screen>
  );
}
