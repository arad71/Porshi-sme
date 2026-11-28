import { router } from 'expo-router';

import { useAuth } from '../../src/auth';
import { DownloadAppLink } from '../../src/download-link';
import { useI18n } from '../../src/i18n';
import { clearCache, useSync } from '../../src/offline';
import { Button, Card, Chips, H, Muted, Row, Screen } from '../../src/ui';

export default function More() {
  const { t, lang, setLang } = useI18n();
  const { user, logout } = useAuth();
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
      <DownloadAppLink />
      <Button title={t.logout} variant="outline" onPress={async () => { await clearCache(); await logout(); }} />
    </Screen>
  );
}
