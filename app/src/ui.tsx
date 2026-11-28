import { useFocusEffect } from 'expo-router';
import { ReactNode, useCallback, useState } from 'react';
import {
  ActivityIndicator, Alert, Platform, Pressable, ScrollView, StyleSheet, Switch, Text, TextInput,
  TextInputProps, View, ViewStyle,
} from 'react-native';

import { ApiError } from './api';
import { useI18n } from './i18n';

export const colors = {
  primary: '#0F766E',
  primaryDark: '#115E59',
  primarySoft: '#CCFBF1',
  bg: '#F5F5F4',
  card: '#FFFFFF',
  text: '#1C1917',
  muted: '#78716C',
  border: '#E7E5E4',
  danger: '#B91C1C',
  dangerSoft: '#FEE2E2',
  warn: '#B45309',
  warnSoft: '#FEF3C7',
};

export function Screen({ children, scroll = true }: { children: ReactNode; scroll?: boolean }) {
  if (!scroll) return <View style={s.screen}>{children}</View>;
  return (
    <ScrollView style={{ backgroundColor: colors.bg }} contentContainerStyle={s.screen} keyboardShouldPersistTaps="handled">
      <View style={s.inner}>{children}</View>
    </ScrollView>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  return <View style={[s.card, style]}>{children}</View>;
}

export function H({ children }: { children: ReactNode }) {
  return <Text style={s.h}>{children}</Text>;
}

export function Muted({ children }: { children: ReactNode }) {
  return <Text style={s.muted}>{children}</Text>;
}

export function Button({
  title, onPress, variant = 'primary', loading, disabled, small,
}: {
  title: string; onPress: () => void; variant?: 'primary' | 'outline' | 'danger';
  loading?: boolean; disabled?: boolean; small?: boolean;
}) {
  const bg = variant === 'primary' ? colors.primary : variant === 'danger' ? colors.danger : 'transparent';
  const fg = variant === 'outline' ? colors.primary : '#fff';
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled || loading}
      style={({ pressed }) => [
        s.btn, small && s.btnSmall,
        { backgroundColor: bg, borderColor: variant === 'outline' ? colors.primary : bg },
        (pressed || disabled) && { opacity: 0.7 },
      ]}
    >
      {loading ? <ActivityIndicator color={fg} /> : <Text style={[s.btnText, small && { fontSize: 14 }, { color: fg }]}>{title}</Text>}
    </Pressable>
  );
}

export function Field({ label, ...props }: TextInputProps & { label: string }) {
  return (
    <View style={{ marginBottom: 12 }}>
      <Text style={s.label}>{label}</Text>
      <TextInput placeholderTextColor={colors.muted} {...props} style={[s.input, props.style]} />
    </View>
  );
}

export function Toggle({ label, value, onChange, hint }: { label: string; value: boolean; onChange: (v: boolean) => void; hint?: string }) {
  return (
    <Pressable onPress={() => onChange(!value)} accessibilityRole="switch" accessibilityState={{ checked: value }}
      style={{ flexDirection: 'row', alignItems: 'center', paddingVertical: 8, gap: 12, marginBottom: 6 }}>
      <View style={{ flex: 1 }}>
        <Text style={s.label}>{label}</Text>
        {hint ? <Text style={s.muted}>{hint}</Text> : null}
      </View>
      <Switch value={value} onValueChange={onChange} trackColor={{ true: colors.primary, false: colors.border }}
        thumbColor="#fff" {...(Platform.OS === 'web' ? { activeThumbColor: '#fff' } : {})} />
    </Pressable>
  );
}

export function Chips<T extends string>({
  options, value, onChange,
}: { options: { value: T; label: string }[]; value: T; onChange: (v: T) => void }) {
  return (
    <View style={s.chips}>
      {options.map((o) => (
        <Pressable key={o.value} onPress={() => onChange(o.value)}
          style={[s.chip, value === o.value && { backgroundColor: colors.primary, borderColor: colors.primary }]}>
          <Text style={{ color: value === o.value ? '#fff' : colors.text }}>{o.label}</Text>
        </Pressable>
      ))}
    </View>
  );
}

export function Row({ left, right, sub, onPress, rightColor }: {
  left: string; right?: string; sub?: string; onPress?: () => void; rightColor?: string;
}) {
  return (
    <Pressable onPress={onPress} disabled={!onPress} style={({ pressed }) => [s.row, pressed && { backgroundColor: colors.bg }]}>
      <View style={{ flex: 1 }}>
        <Text style={s.rowTitle}>{left}</Text>
        {sub ? <Text style={s.muted}>{sub}</Text> : null}
      </View>
      {right ? <Text style={[s.rowRight, rightColor ? { color: rightColor } : null]}>{right}</Text> : null}
    </Pressable>
  );
}

export function Stat({ label, value, tone }: { label: string; value: string; tone?: 'danger' | 'warn' | 'good' }) {
  const bg = tone === 'danger' ? colors.dangerSoft : tone === 'warn' ? colors.warnSoft : tone === 'good' ? colors.primarySoft : colors.card;
  return (
    <View style={[s.stat, { backgroundColor: bg }]}>
      <Text style={s.muted}>{label}</Text>
      <Text style={s.statValue}>{value}</Text>
    </View>
  );
}

export function Empty() {
  const { t } = useI18n();
  return <Text style={[s.muted, { textAlign: 'center', padding: 24 }]}>{t.noData}</Text>;
}

/** Cross-platform alert (Alert.alert is a no-op on web). */
export function notify(msg: string) {
  if (Platform.OS === 'web') window.alert(msg);
  else Alert.alert(msg);
}

/** Cross-platform yes/no confirmation. */
export function confirm(msg: string, okLabel = 'OK', cancelLabel = 'Cancel'): Promise<boolean> {
  if (Platform.OS === 'web') return Promise.resolve(window.confirm(msg));
  return new Promise((resolve) =>
    Alert.alert('', msg, [
      { text: cancelLabel, style: 'cancel', onPress: () => resolve(false) },
      { text: okLabel, onPress: () => resolve(true) },
    ], { cancelable: true, onDismiss: () => resolve(false) }),
  );
}

export function useErrorMessage() {
  const { t } = useI18n();
  return (e: unknown) => {
    if (e instanceof ApiError) {
      if (e.status === 0) return t.networkError;
      if (e.status === 429) return t.tooMany;
      if (e.status === 403 && /suspended/i.test(e.message)) return t.shopSuspendedMsg;
      if (e.status === 403 && /set up by Hisab Khata/i.test(e.message)) return t.newShopContact;
      return e.message;
    }
    return t.error;
  };
}

/** Load data when the screen gains focus; returns [data, reload, loading]. */
export function useLoad<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(false);
  const err = useErrorMessage();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const reload = useCallback(async () => {
    setLoading(true);
    try {
      setData(await fn());
    } catch (e) {
      notify(err(e));
    } finally {
      setLoading(false);
    }
  }, deps);
  useFocusEffect(useCallback(() => { reload(); }, [reload]));
  return [data, reload, loading] as const;
}

export const s = StyleSheet.create({
  screen: { flexGrow: 1, backgroundColor: colors.bg },
  inner: { padding: 16, gap: 12, width: '100%', maxWidth: 900, alignSelf: 'center' },
  card: { backgroundColor: colors.card, borderRadius: 12, padding: 14, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: 18, fontWeight: '700', color: colors.text, marginBottom: 8 },
  muted: { color: colors.muted, fontSize: 13 },
  label: { color: colors.text, fontSize: 14, marginBottom: 4, fontWeight: '600' },
  input: {
    borderWidth: 1, borderColor: colors.border, borderRadius: 10, paddingHorizontal: 12,
    paddingVertical: 10, fontSize: 16, backgroundColor: '#fff', color: colors.text,
  },
  btn: { borderRadius: 10, paddingVertical: 14, paddingHorizontal: 16, alignItems: 'center', borderWidth: 1.5 },
  btnSmall: { paddingVertical: 8, paddingHorizontal: 12 },
  btnText: { fontSize: 16, fontWeight: '700' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 6, paddingHorizontal: 12, backgroundColor: '#fff' },
  row: { flexDirection: 'row', alignItems: 'center', paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: colors.border, gap: 8 },
  rowTitle: { fontSize: 16, color: colors.text, fontWeight: '600' },
  rowRight: { fontSize: 16, fontWeight: '700', color: colors.text },
  stat: { flexBasis: '47%', flexGrow: 1, borderRadius: 12, padding: 14, borderWidth: 1, borderColor: colors.border },
  statValue: { fontSize: 22, fontWeight: '800', color: colors.text, marginTop: 4 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
});
