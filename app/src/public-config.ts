import { useEffect, useState } from 'react';
import { Platform } from 'react-native';

import { api } from './api';

export interface ShopBrand { id: number; name: string; color: string }
export interface PublicConfig {
  self_signup: boolean;
  main_domain?: string;
  /** set when the web app is opened on a shop's own address (electric.dokan… or the shop's domain) */
  shop?: ShopBrand | null;
}
let cached: PublicConfig | null = null;
let pending: Promise<PublicConfig> | null = null;

export function loadPublicConfig(): Promise<PublicConfig> {
  if (cached) return Promise.resolve(cached);
  pending ??= api.get<PublicConfig>('/public/config').then((c) => (cached = c)).catch(() => ({ self_signup: false }));
  return pending;
}

/** Server settings the app needs before login. */
export function usePublicConfig(): PublicConfig {
  const [cfg, setCfg] = useState<PublicConfig>(cached ?? { self_signup: false });
  useEffect(() => { if (!cached) loadPublicConfig().then(setCfg); }, []);
  return cfg;
}

/** Base URL of the main website ('' when already on it). Pages like the privacy policy and the
 *  download section only exist there, not on shop addresses. */
export function platformBase(): string {
  if (Platform.OS !== 'web' || !cached?.main_domain || cached.main_domain === 'localhost') return '';
  return window.location.hostname === cached.main_domain ? '' : `https://${cached.main_domain}`;
}
