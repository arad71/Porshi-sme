import { useEffect, useState } from 'react';

import { api } from './api';

export interface PublicConfig { self_signup: boolean }
let cached: PublicConfig | null = null;

/** Server settings the app needs before login (e.g. whether people may open shops themselves). */
export function usePublicConfig(): PublicConfig {
  const [cfg, setCfg] = useState<PublicConfig>(cached ?? { self_signup: false });
  useEffect(() => {
    if (cached) return;
    api.get<PublicConfig>('/public/config').then((c) => { cached = c; setCfg(c); }).catch(() => {});
  }, []);
  return cfg;
}
