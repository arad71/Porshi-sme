import { useState } from 'react';

import { api, TokenRes } from './api';
import { useAuth } from './auth';
import { useI18n } from './i18n';
import { Button, Card, Field, notify, useErrorMessage } from './ui';

export function PasswordForm({ onDone }: { onDone?: () => void }) {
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
      onDone?.();
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <Field label={t.currentPassword} value={f.current} onChangeText={(v) => setF({ ...f, current: v })} secureTextEntry />
      <Field label={`${t.newPassword} (6+)`} value={f.next} onChangeText={(v) => setF({ ...f, next: v })} secureTextEntry />
      <Field label={t.confirmPassword} value={f.again} onChangeText={(v) => setF({ ...f, again: v })} secureTextEntry />
      <Button title={t.save} onPress={save} loading={busy} />
    </Card>
  );
}
