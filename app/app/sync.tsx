import { Text, View } from 'react-native';

import { useI18n } from '../src/i18n';
import { useSync } from '../src/offline';
import { Button, Card, colors, confirm, Empty, s, Screen } from '../src/ui';

export default function SyncScreen() {
  const { t, money } = useI18n();
  const { queue, syncNow, syncing, discard, retryFailed, failed, lastError } = useSync();

  return (
    <Screen>
      {lastError === 'offline' && <Text style={s.muted}>{t.networkError}</Text>}
      <Button title={t.syncNow} onPress={syncNow} loading={syncing} />
      {failed > 0 && <Button title={t.retry} variant="outline" onPress={retryFailed} />}
      <Card>
        {queue.length === 0 ? <Empty /> : queue.map((q) => (
          <View key={q.body.client_ref} style={[s.row, { flexWrap: 'wrap' }]}>
            <View style={{ flex: 1, minWidth: 160 }}>
              <Text style={s.rowTitle}>{money(q.total)}{q.customer_name ? ` · ${q.customer_name}` : ''}</Text>
              <Text style={s.muted}>{q.body.sale_date} · {q.body.items.length} items · {t.pendingInvoice}</Text>
              {q.error && <Text style={{ color: colors.danger }}>{q.error}</Text>}
            </View>
            {q.error && (
              <Button small variant="danger" title={t.discard}
                onPress={async () => { if (await confirm(t.confirmDiscard, t.discard, t.cancel)) discard(q.body.client_ref); }} />
            )}
          </View>
        ))}
      </Card>
    </Screen>
  );
}
