import { useState } from 'react';
import { Pressable, Text } from 'react-native';

import { openPrivacy } from '../src/account';

import { useAuth } from '../src/auth';
import { useI18n } from '../src/i18n';
import { Button, Card, Chips, colors, Field, notify, s, Screen, useErrorMessage } from '../src/ui';

export default function Register() {
  const { t } = useI18n();
  const { register } = useAuth();
  const err = useErrorMessage();
  const [f, setF] = useState({ business_name: '', business_type: 'retail', address: '', name: '', phone: '', password: '' });
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v });

  const submit = async () => {
    if (!f.business_name || !f.name || !f.phone || f.password.length < 6) return notify(t.required);
    setBusy(true);
    try {
      await register(f);
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  const types = Object.entries(t.bizTypes).map(([value, label]) => ({ value, label }));
  return (
    <Screen>
      <Card>
        <Field label={t.businessName} value={f.business_name} onChangeText={set('business_name')} />
        <Text style={s.label}>{t.businessType}</Text>
        <Chips options={types} value={f.business_type} onChange={set('business_type')} />
        <Field label={t.address} value={f.address} onChangeText={set('address')} placeholder="কুষ্টিয়া" />
        <Field label={t.yourName} value={f.name} onChangeText={set('name')} />
        <Field label={t.phone} value={f.phone} onChangeText={set('phone')} keyboardType="phone-pad" placeholder="01XXXXXXXXX" />
        <Field label={`${t.password} (6+)`} value={f.password} onChangeText={set('password')} secureTextEntry />
        <Button title={t.register} onPress={submit} loading={busy} />
        <Pressable onPress={openPrivacy} style={{ marginTop: 12 }}>
          <Text style={[s.muted, { textAlign: 'center' }]}>{t.agreePrivacy} <Text style={{ color: colors.primary, textDecorationLine: 'underline' }}>{t.privacy}</Text></Text>
        </Pressable>
      </Card>
    </Screen>
  );
}
