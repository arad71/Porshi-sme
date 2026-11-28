import { router, Stack, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';

import { api } from '../src/api';
import { parseNum, useI18n } from '../src/i18n';
import { Button, Card, Field, notify, Screen, useErrorMessage } from '../src/ui';

export default function PartyForm() {
  const { t } = useI18n();
  const err = useErrorMessage();
  const { type = 'customers' } = useLocalSearchParams<{ type?: 'customers' | 'suppliers' }>();
  const [f, setF] = useState({ name: '', phone: '', address: '', opening_balance: '' });
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v });

  const save = async () => {
    if (!f.name.trim()) return notify(t.required);
    setBusy(true);
    try {
      await api.post(`/${type}`, {
        name: f.name.trim(), phone: f.phone || null, address: f.address || null, opening_balance: parseNum(f.opening_balance),
      });
      router.back();
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Stack.Screen options={{ title: type === 'suppliers' ? t.newSupplier : t.newCustomer }} />
      <Card>
        <Field label={`${t.name} *`} value={f.name} onChangeText={set('name')} autoFocus />
        <Field label={t.phone} value={f.phone} onChangeText={set('phone')} keyboardType="phone-pad" />
        <Field label={t.address} value={f.address} onChangeText={set('address')} />
        <Field label={t.openingBalance} value={f.opening_balance} onChangeText={set('opening_balance')} keyboardType="decimal-pad" placeholder="0" />
        <Button title={t.save} onPress={save} loading={busy} />
      </Card>
    </Screen>
  );
}
