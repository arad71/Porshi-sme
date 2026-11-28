import { Platform, Pressable, Text } from 'react-native';

import { useI18n } from './i18n';
import { colors } from './ui';

/** Web only: takes the user from the web app to the website's download section. */
export function DownloadAppLink() {
  const { t } = useI18n();
  if (Platform.OS !== 'web') return null;
  return (
    <Pressable onPress={() => { window.location.href = '/#download'; }} style={{ padding: 10, alignItems: 'center' }}>
      <Text style={{ color: colors.primary, fontWeight: '700' }}>{t.downloadApp}</Text>
    </Pressable>
  );
}
