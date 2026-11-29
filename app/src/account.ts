import * as FileSystem from 'expo-file-system/legacy';
import * as Sharing from 'expo-sharing';
import { Linking, Platform } from 'react-native';

import { API_URL, ApiError, getToken, SITE_URL } from './api';
import { platformBase } from './public-config';

/** Download the shop's data export (zip). Web: browser download. Phone: share sheet (save to Files/Drive/WhatsApp). */
export async function downloadExport() {
  const url = `${API_URL}/export`;
  const headers = { Authorization: `Bearer ${getToken()}` };
  if (Platform.OS === 'web') {
    const res = await fetch(url, { headers });
    if (!res.ok) throw new ApiError(res.status, (await res.json().catch(() => ({}))).detail ?? 'error');
    const name = /filename="([^"]+)"/.exec(res.headers.get('content-disposition') ?? '')?.[1] ?? 'hisab-khata.zip';
    const a = document.createElement('a');
    a.href = URL.createObjectURL(await res.blob());
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    return;
  }
  const target = `${FileSystem.cacheDirectory}hisab-khata-export.zip`;
  const res = await FileSystem.downloadAsync(url, target, { headers });
  if (res.status !== 200) throw new ApiError(res.status, 'error');
  await Sharing.shareAsync(res.uri, { mimeType: 'application/zip', dialogTitle: 'hisab-khata.zip' });
}

export function openPrivacy() {
  if (Platform.OS === 'web') window.open(`${platformBase()}/privacy.html`, '_blank');
  else Linking.openURL(`${SITE_URL}/privacy.html`);
}
