import { router } from 'expo-router';
import { Pressable, Text } from 'react-native';

import { useI18n } from './i18n';
import { useSync } from './offline';
import { colors } from './ui';

/** Shows when sales are waiting on this device. Tap to open the offline queue. */
export function SyncBanner() {
  const { t, num, lang } = useI18n();
  const { pending, failed, syncing } = useSync();
  if (pending === 0 && failed === 0) return null;
  const n = (v: number) => num(v);
  const parts = [];
  if (pending) parts.push(lang === 'bn' ? `${n(pending)}${t.pendingSync}` : `${n(pending)} ${t.pendingSync}`);
  if (failed) parts.push(lang === 'bn' ? `${n(failed)}${t.failedSync}` : `${n(failed)} ${t.failedSync}`);
  return (
    <Pressable onPress={() => router.push('/sync')}
      style={{ backgroundColor: failed ? colors.dangerSoft : colors.warnSoft, borderRadius: 10, padding: 12,
        borderWidth: 1, borderColor: failed ? colors.danger : colors.warn }}>
      <Text style={{ color: colors.text, fontWeight: '700' }}>
        {syncing ? '⟳ ' : '☁ '}{parts.join(' · ')}  ›
      </Text>
    </Pressable>
  );
}
