import { Link } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { useAuth } from '../src/auth';
import { DownloadAppLink } from '../src/download-link';
import { usePublicConfig } from '../src/public-config';
import { useI18n } from '../src/i18n';
import { Button, Card, colors, Field, notify, Screen, useErrorMessage } from '../src/ui';

function LangToggle() {
  const { lang, setLang } = useI18n();
  return (
    <Pressable onPress={() => setLang(lang === 'bn' ? 'en' : 'bn')} style={{ alignSelf: 'flex-end', padding: 8 }}>
      <Text style={{ color: colors.primary, fontWeight: '700' }}>{lang === 'bn' ? 'English' : 'বাংলা'}</Text>
    </Pressable>
  );
}

export default function Login() {
  const { t } = useI18n();
  const { login } = useAuth();
  const { self_signup, shop } = usePublicConfig();
  const err = useErrorMessage();
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    if (!phone || !password) return notify(t.required);
    setBusy(true);
    try {
      await login(phone, password, shop?.id);
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <View style={{ maxWidth: 420, width: '100%', alignSelf: 'center', marginTop: 48 }}>
        <LangToggle />
        {shop ? (
          <>
            <Text style={{ fontSize: 30, fontWeight: '800', color: shop.color, textAlign: 'center' }}>{shop.name}</Text>
            <Text style={{ textAlign: 'center', color: colors.text, fontWeight: '600' }}>{t.shopLogin}</Text>
            <Text style={{ textAlign: 'center', color: colors.muted, marginBottom: 24, fontSize: 13 }}>{t.poweredBy}</Text>
          </>
        ) : (
          <>
            <Text style={{ fontSize: 34, fontWeight: '800', color: colors.primary, textAlign: 'center' }}>{t.appName}</Text>
            <Text style={{ textAlign: 'center', color: colors.muted, marginBottom: 24 }}>{t.tagline}</Text>
          </>
        )}
        <Card>
          <Field label={t.phone} value={phone} onChangeText={setPhone} keyboardType="phone-pad" placeholder="01XXXXXXXXX" autoComplete="tel" />
          <Field label={t.password} value={password} onChangeText={setPassword} secureTextEntry onSubmitEditing={submit} />
          <Button title={t.login} onPress={submit} loading={busy} />
        </Card>
        <Link href="/forgot" style={{ textAlign: 'center', marginTop: 14, color: colors.muted }}>{t.forgot}</Link>
        {self_signup ? (
          <Link href="/register" style={{ textAlign: 'center', marginTop: 16, color: colors.primary, fontWeight: '600' }}>
            {t.noAccount}
          </Link>
        ) : (
          !shop && <Text style={{ textAlign: 'center', marginTop: 16, color: colors.muted }}>{t.newShopContact}</Text>
        )}
        <DownloadAppLink />
      </View>
    </Screen>
  );
}
