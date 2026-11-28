import { router } from 'expo-router';
import { useState } from 'react';
import { Text } from 'react-native';

import { api, TokenRes } from '../src/api';
import { downloadExport } from '../src/account';
import { useAuth } from '../src/auth';
import { useI18n } from '../src/i18n';
import { clearCache } from '../src/offline';
import { Button, Card, colors, confirm, Field, H, notify, Screen, useErrorMessage } from '../src/ui';

export default function DeleteShop() {
  const { t } = useI18n();
  const err = useErrorMessage();
  const { user, signInWith, logout } = useAuth();
  const [name, setName] = useState('');
  const [pw, setPw] = useState('');
  const [busy, setBusy] = useState(false);
  const shopName = user?.business.name ?? '';
  const ready = name.trim() === shopName.trim() && pw.length > 0;

  const remove = async () => {
    if (!(await confirm(t.deleteConfirm, t.deleteShop, t.cancel))) return;
    setBusy(true);
    try {
      const r = await api.post<{ deleted: boolean; account_deleted: boolean; next: TokenRes | null }>(
        '/shop/delete', { confirm_name: name.trim(), password: pw });
      await clearCache();
      notify(t.shopDeleted);
      if (r.next) {
        await signInWith(r.next);
        router.dismissAll();
        router.replace('/');
      } else {
        await logout();
      }
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Card style={{ borderColor: colors.danger }}>
        <H>{shopName}</H>
        <Text style={{ color: colors.danger, marginBottom: 12 }}>{t.deleteWarn}</Text>
        <Button variant="outline" title={`⬇ ${t.exportData}`} onPress={() => downloadExport().catch((e) => notify(err(e)))} />
      </Card>
      <Card>
        <Field label={`${t.typeShopName}: ${shopName}`} value={name} onChangeText={setName} autoCorrect={false} />
        <Field label={t.password} value={pw} onChangeText={setPw} secureTextEntry />
        <Button variant="danger" title={t.deleteShop} onPress={remove} loading={busy} disabled={!ready} />
      </Card>
    </Screen>
  );
}
