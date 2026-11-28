import { Linking, Platform } from 'react-native';

import { api, Num } from './api';
import { groupIndian, toBnDigits } from './i18n';
import { notify } from './ui';

export interface SmsResult { sent: number; skipped: number; failed: number; remaining_quota: number; detail: string[] }

/** Same wording the server uses, for sending from the shopkeeper's own SIM (free, no quota). */
export function reminderText(customer: string, shop: string, shopPhone: string, due: Num) {
  const amt = toBnDigits(groupIndian(Number(due), 2));
  return `প্রিয় ${customer}, ${shop}-এ আপনার বাকি ৳${amt}। অনুগ্রহ করে পরিশোধ করুন। যোগাযোগ: ${shopPhone}। ধন্যবাদ।`;
}

export function openPhoneSms(phone: string, body: string) {
  const sep = Platform.OS === 'ios' ? '&' : '?';
  Linking.openURL(`sms:${phone}${sep}body=${encodeURIComponent(body)}`).catch(() => notify(body));
}

export async function sendAutoReminder(path: string, labels: { sent: string; skipped: string; failed: string; left: string }, n: (v: number) => string = String) {
  const r = await api.post<SmsResult>(path);
  const lines = [
    `${labels.sent}: ${n(r.sent)}`, `${labels.skipped}: ${n(r.skipped)}`,
    ...(r.failed ? [`${labels.failed}: ${n(r.failed)}`] : []),
    `${labels.left}: ${n(r.remaining_quota)}`,
    ...r.detail.slice(0, 8),
  ];
  notify(lines.join('\n'));
}
