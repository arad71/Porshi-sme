import { useState } from 'react';
import { Text } from 'react-native';

import { api, TokenRes } from '../src/api';
import { useAuth } from '../src/auth';
import { useI18n } from '../src/i18n';
import { Button, Card, colors, Field, notify, Screen, useErrorMessage } from '../src/ui';

export default function Forgot() {
  const { t } = useI18n();
  const err = useErrorMessage();
  const { signInWith } = useAuth();
  const [phone, setPhone] = useState('');
  const [sent, setSent] = useState(false);
  const [code, setCode] = useState('');
  const [pw, setPw] = useState('');
  const [busy, setBusy] = useState(false);

  const send = async () => {
    if (phone.trim().length < 10) return notify(t.required);
    setBusy(true);
    try {
      await api.post('/auth/forgot', { phone: phone.trim() });
      setSent(true);
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  const reset = async () => {
    if (!code.trim() || pw.length < 6) return notify(t.required);
    setBusy(true);
    try {
      await signInWith(await api.post<TokenRes>('/auth/reset', { phone: phone.trim(), code: code.trim(), new_password: pw }));
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Card>
        <Field label={t.phone} value={phone} onChangeText={setPhone} keyboardType="phone-pad" placeholder="01XXXXXXXXX" editable={!sent} />
        {!sent ? (
          <Button title={t.sendCode} onPress={send} loading={busy} />
        ) : (
          <>
            <Text style={{ color: colors.primary, marginBottom: 12 }}>{t.codeSent}</Text>
            <Field label={t.code} value={code} onChangeText={setCode} keyboardType="number-pad" maxLength={6} autoComplete="one-time-code" />
            <Field label={`${t.newPassword} (6+)`} value={pw} onChangeText={setPw} secureTextEntry />
            <Button title={t.resetPassword} onPress={reset} loading={busy} />
            <Text style={{ height: 10 }} />
            <Button small variant="outline" title={t.sendCode} onPress={send} disabled={busy} />
          </>
        )}
      </Card>
    </Screen>
  );
}
