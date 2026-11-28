import { router } from 'expo-router';

import { api } from '../../src/api';
import { downloadExport, openPrivacy } from '../../src/account';

import { useAuth } from '../../src/auth';
import { DownloadAppLink } from '../../src/download-link';
import { useI18n } from '../../src/i18n';
import { clearCache, useSync } from '../../src/offline';
import { Button, Card, Chips, confirm, H, Muted, notify, Row, Screen, useErrorMessage } from '../../src/ui';

export default function More() {
  const { t, lang, setLang } = useI18n();
  const { user, logout } = useAuth();
  const err = useErrorMessage();
  const isOwner = user?.role === 'owner';
  const { queue } = useSync();
  const shopCount = user?.shops?.length ?? 1;
  return (
    <Screen>
      <Card>
        <H>{user?.business.name}</H>
        <Row left={shopCount > 1 ? `${t.switchShop} / ${t.newShop}` : t.addShop}
          sub={shopCount > 1 ? `${t.myShops}: ${shopCount}` : undefined} right="›" onPress={() => router.push('/shops')} />
        <Row left={t.staff} sub={user?.role === 'owner' ? t.addStaff : undefined} right="›" onPress={() => router.push('/staff')} />
        <Row left={`🌐 ${t.myWebsite}`} right="›" onPress={() => router.push('/website')} />
        <Row left={`🛍 ${t.onlineOrders}`} right="›" onPress={() => router.push('/orders')} />
      </Card>
      <Card>
        <Row left={t.salesHistory} right="›" onPress={() => router.push('/sales')} />
        <Row left={t.newPurchase} right="›" onPress={() => router.push('/purchase')} />
        <Row left={t.suppliers} right="›" onPress={() => router.push('/suppliers')} />
        <Row left={t.expenses} right="›" onPress={() => router.push('/expenses')} />
        <Row left={t.offlineQueue} right={queue.length ? `${queue.length} ›` : '›'} onPress={() => router.push('/sync')} />
      </Card>
      <Card>
        <H>{t.settings}</H>
        <Muted>{t.language}</Muted>
        <Chips value={lang} onChange={setLang} options={[{ value: 'bn', label: 'বাংলা' }, { value: 'en', label: 'English' }]} />
        <Row left={user?.name ?? ''} sub={`${user?.phone} · ${user?.role === 'owner' ? t.owner : t.staffRole}`} right={user?.business.plan.toUpperCase()} />
      </Card>
      <Card>
        <H>{t.security}</H>
        <Row left={t.changePassword} right="›" onPress={() => router.push('/password')} />
        {isOwner && <Row left={t.activity} right="›" onPress={() => router.push('/activity')} />}
        {isOwner && <Row left={`⬇ ${t.exportData}`} sub={t.exportHint} right="›" onPress={() => downloadExport().catch((e) => notify(err(e)))} />}
        <Row left={t.logoutAll} right="›" onPress={async () => {
          if (!(await confirm(t.logoutAllConfirm, t.logoutAll, t.cancel))) return;
          try { await api.post('/auth/logout-all'); } catch { /* signed out below either way */ }
          await clearCache(); await logout();
        }} />
        <Row left={t.privacy} right="›" onPress={openPrivacy} />
        {isOwner && <Row left={t.deleteShop} rightColor="#B91C1C" right="›" onPress={() => router.push('/delete-shop')} />}
      </Card>
      <DownloadAppLink />
      <Button title={t.logout} variant="outline" onPress={async () => { await clearCache(); await logout(); }} />
    </Screen>
  );
}
