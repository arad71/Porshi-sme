import { useState } from 'react';
import { View } from 'react-native';

import { api, Member } from '../src/api';
import { useAuth } from '../src/auth';
import { useI18n } from '../src/i18n';
import { Button, Card, colors, confirm, Empty, Field, H, Muted, notify, Row, Screen, useErrorMessage, useLoad } from '../src/ui';

export default function Staff() {
  const { t } = useI18n();
  const err = useErrorMessage();
  const { user } = useAuth();
  const [members, reload] = useLoad(() => api.get<Member[]>('/auth/members'));
  const [f, setF] = useState({ name: '', phone: '', password: '' });
  const [busy, setBusy] = useState(false);
  const isOwner = user?.role === 'owner';

  const add = async () => {
    if (!f.name.trim() || !f.phone.trim()) return notify(t.required);
    setBusy(true);
    try {
      await api.post('/auth/staff', { name: f.name.trim(), phone: f.phone.trim(), password: f.password || null });
      setF({ name: '', phone: '', password: '' });
      reload();
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  const remove = async (m: Member) => {
    if (!(await confirm(`${m.name}: ${t.confirmRemove}`, t.remove, t.cancel))) return;
    try {
      await api.del(`/auth/members/${m.user_id}`);
      reload();
    } catch (e) {
      notify(err(e));
    }
  };

  return (
    <Screen>
      <Card>
        <H>{user?.business.name}</H>
        {(members ?? []).length === 0 ? <Empty /> : members!.map((m) => (
          <View key={m.user_id} style={{ flexDirection: 'row', alignItems: 'center' }}>
            <View style={{ flex: 1 }}>
              <Row left={m.name} sub={m.phone} right={m.role === 'owner' ? t.owner : t.staffRole}
                rightColor={m.role === 'owner' ? colors.primary : undefined} />
            </View>
            {isOwner && m.role !== 'owner' && (
              <View style={{ marginLeft: 8 }}><Button small variant="danger" title={t.remove} onPress={() => remove(m)} /></View>
            )}
          </View>
        ))}
      </Card>
      {isOwner && (
        <Card>
          <H>{t.addStaff}</H>
          <Field label={t.name} value={f.name} onChangeText={(v) => setF({ ...f, name: v })} />
          <Field label={t.phone} value={f.phone} onChangeText={(v) => setF({ ...f, phone: v })} keyboardType="phone-pad" placeholder="01XXXXXXXXX" />
          <Field label={t.passwordNewOnly} value={f.password} onChangeText={(v) => setF({ ...f, password: v })} secureTextEntry />
          <Muted>{t.staffHint}</Muted>
          <View style={{ marginTop: 12 }}><Button title={t.addStaff} onPress={add} loading={busy} /></View>
        </Card>
      )}
    </Screen>
  );
}
