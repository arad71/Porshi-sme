import { router } from 'expo-router';
import { useState } from 'react';
import { Text, View } from 'react-native';

import { useAuth } from '../src/auth';
import { useI18n } from '../src/i18n';
import { useSync } from '../src/offline';
import { Button, Card, Chips, colors, Field, H, notify, Row, s, Screen, useErrorMessage } from '../src/ui';

export default function Shops() {
  const { t, num } = useI18n();
  const err = useErrorMessage();
  const { user, switchShop, createShop } = useAuth();
  const { pending } = useSync();
  const [busyId, setBusyId] = useState<number | null>(null);
  const [form, setForm] = useState({ business_name: '', business_type: 'retail', address: '' });
  const [creating, setCreating] = useState(false);
  const shops = user?.shops ?? (user ? [{ ...user.business, role: user.role }] : []);
  const types = Object.entries(t.bizTypes).map(([value, label]) => ({ value, label }));

  const open = async (id: number) => {
    if (id === user?.business.id) return router.back();
    setBusyId(id);
    try {
      await switchShop(id);
      router.dismissAll();
      router.replace('/');
    } catch (e) {
      notify(err(e));
    } finally {
      setBusyId(null);
    }
  };

  const create = async () => {
    if (!form.business_name.trim()) return notify(t.required);
    setCreating(true);
    try {
      await createShop({ ...form, business_name: form.business_name.trim(), address: form.address || undefined });
      notify(t.shopCreated);
      router.dismissAll();
      router.replace('/');
    } catch (e) {
      notify(err(e));
    } finally {
      setCreating(false);
    }
  };

  return (
    <Screen>
      <Card>
        <H>{t.myShops}</H>
        {shops.map((sh) => {
          const active = sh.id === user?.business.id;
          return (
            <Row key={sh.id} left={sh.name}
              sub={`${(t.bizTypes as Record<string, string>)[sh.business_type] ?? sh.business_type} · ${sh.role === 'owner' ? t.owner : t.staffRole}`}
              right={busyId === sh.id ? '…' : active ? `✓ ${t.current}` : '›'}
              rightColor={active ? colors.primary : undefined}
              onPress={() => open(sh.id)} />
          );
        })}
        {pending > 0 && <Text style={[s.muted, { marginTop: 8 }]}>☁ {num(pending)} {t.pendingSync}</Text>}
      </Card>
      <Card>
        <H>{t.addShop}</H>
        <Field label={t.businessName} value={form.business_name} onChangeText={(v) => setForm({ ...form, business_name: v })} />
        <Text style={s.label}>{t.businessType}</Text>
        <Chips options={types} value={form.business_type} onChange={(v) => setForm({ ...form, business_type: v })} />
        <Field label={t.address} value={form.address} onChangeText={(v) => setForm({ ...form, address: v })} />
        <View style={{ marginTop: 4 }}>
          <Button title={`+ ${t.newShop}`} onPress={create} loading={creating} />
        </View>
      </Card>
    </Screen>
  );
}
