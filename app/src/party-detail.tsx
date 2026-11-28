import { router, Stack, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Linking, View } from 'react-native';

import { api, Party, Payment, Sale } from './api';
import { useAuth } from './auth';
import { openPhoneSms, reminderText, sendAutoReminder } from './sms';
import { parseNum, useI18n } from './i18n';
import { Button, Card, Chips, colors, Empty, Field, H, notify, Row, Screen, Stat, useErrorMessage, useLoad } from './ui';

type Method = 'cash' | 'bkash' | 'nagad' | 'bank';

/** Shared detail screen: customer (collect baki) or supplier (pay dues). */
export function PartyDetail({ type }: { type: 'customers' | 'suppliers' }) {
  const { t, money, num } = useI18n();
  const err = useErrorMessage();
  const { user } = useAuth();
  const { id } = useLocalSearchParams<{ id: string }>();
  const [party, reloadParty] = useLoad(() => api.get<Party>(`/${type}/${id}`), [id]);
  const [payments, reloadPayments] = useLoad(() => api.get<Payment[]>(`/${type}/${id}/payments`), [id]);
  const [sales] = useLoad(() => (type === 'customers' ? api.get<Sale[]>(`/sales?customer_id=${id}&limit=30`) : Promise.resolve([] as Sale[])), [id]);
  const [amount, setAmount] = useState('');
  const [method, setMethod] = useState<Method>('cash');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);

  const pay = async () => {
    const a = parseNum(amount);
    if (a <= 0) return notify(t.required);
    setBusy(true);
    try {
      await api.post(`/${type}/${id}/payments`, { amount: a, method, note: note || null });
      setAmount(''); setNote('');
      reloadParty(); reloadPayments();
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  if (!party) return <Screen><Empty /></Screen>;
  const methods: { value: Method; label: string }[] = [
    { value: 'cash', label: t.cash }, { value: 'bkash', label: t.bkash }, { value: 'nagad', label: t.nagad }, { value: 'bank', label: t.bank },
  ];

  return (
    <Screen>
      <Stack.Screen options={{ title: party.name }} />
      <View style={{ flexDirection: 'row', gap: 10 }}>
        <Stat label={t.balance} value={money(party.balance)} tone={Number(party.balance) > 0 ? 'danger' : 'good'} />
      </View>
      {party.phone && (
        <Button variant="outline" title={`📞 ${party.phone}`} onPress={() => Linking.openURL(`tel:${party.phone}`)} />
      )}
      {type === 'customers' && party.phone && Number(party.balance) > 0 && (
        <Card>
          <H>{t.smsReminder}</H>
          <View style={{ gap: 8 }}>
            <Button small variant="outline" title={t.smsPhone} onPress={() =>
              openPhoneSms(party.phone!, reminderText(party.name, user?.business.name ?? '', user?.phone ?? '', party.balance))} />
            <Button small title={t.smsAuto} onPress={async () => {
              try {
                await sendAutoReminder(`/customers/${id}/remind`,
                  { sent: t.smsSent, skipped: t.smsSkipped, failed: t.smsFailed, left: t.smsLeft }, num);
              } catch (e) { notify(err(e)); }
            }} />
          </View>
        </Card>
      )}
      <Card>
        <H>{type === 'customers' ? t.collect : t.paySupplier}</H>
        <Field label={t.amount} value={amount} onChangeText={setAmount} keyboardType="decimal-pad" placeholder={String(Number(party.balance))} />
        <Chips value={method} onChange={setMethod} options={methods} />
        <Field label={t.note} value={note} onChangeText={setNote} />
        <Button title={t.save} onPress={pay} loading={busy} />
      </Card>
      <Card>
        <H>{t.history}</H>
        {(payments ?? []).map((p) => (
          <Row key={`p${p.id}`} left={`${t.amount} · ${t[p.method as Method] ?? p.method}`} sub={`${p.payment_date}${p.note ? ` · ${p.note}` : ''}`}
            right={`- ${money(p.amount)}`} rightColor={colors.primary} />
        ))}
        {(sales ?? []).map((s) => (
          <Row key={`s${s.id}`} left={s.invoice_no} sub={`${s.sale_date} · ${t.total} ${money(s.total)}`}
            right={Number(s.due) > 0 ? `+ ${money(s.due)}` : undefined} rightColor={colors.danger}
            onPress={() => router.push(`/sale/${s.id}`)} />
        ))}
        {(payments ?? []).length + (sales ?? []).length === 0 && <Empty />}
      </Card>
    </Screen>
  );
}
