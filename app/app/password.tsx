import { router } from 'expo-router';
import { useState } from 'react';

import { api, TokenRes } from '../src/api';
import { useAuth } from '../src/auth';
import { useI18n } from '../src/i18n';
import { Button, Card, Field, notify, Screen, useErrorMessage } from '../src/ui';

export default function ChangePassword() {
  const { t } = useI18n();
  const err = useErrorMessage();
  const { signInWith } = useAuth();
  const [f, setF] = useState({ current: '', next: '', again: '' });
  const [busy, setBusy] = useState(false);

  const save = async () => {
    if (!f.current || f.next.length < 6) return notify(t.required);
    if (f.next !== f.again) return notify(t.passwordMismatch);
    setBusy(true);
    try {
      await signInWith(await api.post<TokenRes>('/auth/password', { current_password: f.current, new_password: f.next }));
      notify(t.passwordChanged);
      router.back();
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Card>
        <Field label={t.currentPassword} value={f.current} onChangeText={(v) => setF({ ...f, current: v })} secureTextEntry />
        <Field label={`${t.newPassword} (6+)`} value={f.next} onChangeText={(v) => setF({ ...f, next: v })} secureTextEntry />
        <Field label={t.confirmPassword} value={f.again} onChangeText={(v) => setF({ ...f, again: v })} secureTextEntry />
        <Button title={t.save} onPress={save} loading={busy} />
      </Card>
    </Screen>
  );
}
