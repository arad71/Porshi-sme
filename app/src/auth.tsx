import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from 'react';

import { api, ApiError, loadToken, setToken, setUnauthorizedHandler, User } from './api';

const USER_KEY = 'sme.user';

interface AuthState {
  user: User | null;
  ready: boolean;
  /** preferShopId: open this shop after login if the account belongs to it (shop-branded login) */
  login: (phone: string, password: string, preferShopId?: number) => Promise<void>;
  register: (data: Record<string, string>) => Promise<void>;
  logout: () => Promise<void>;
  switchShop: (businessId: number) => Promise<void>;
  createShop: (data: { business_name: string; business_type: string; address?: string }) => Promise<void>;
  /** use a token returned by password reset / change / shop deletion */
  signInWith: (res: { access_token: string; user: User }) => Promise<void>;
}

/** Saved screen data belongs to one shop; drop it when the active shop changes. */
async function clearShopCache() {
  const keys = (await AsyncStorage.getAllKeys()).filter((k) => k.startsWith('sme.cache:'));
  await AsyncStorage.multiRemove(keys);
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  const logout = useCallback(async () => {
    await setToken(null);
    await AsyncStorage.removeItem(USER_KEY);
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => void logout());
    (async () => {
      try {
        if (await loadToken()) {
          const me = await api.get<User>('/auth/me');
          await AsyncStorage.setItem(USER_KEY, JSON.stringify(me));
          setUser(me);
        }
      } catch (e) {
        // offline at startup: keep the shop working with the last known user
        if (e instanceof ApiError && e.status === 0) {
          const raw = await AsyncStorage.getItem(USER_KEY);
          if (raw) setUser(JSON.parse(raw));
        }
      } finally {
        setReady(true);
      }
    })();
  }, [logout]);

  const handle = async (res: { access_token: string; user: User }) => {
    await setToken(res.access_token);
    await AsyncStorage.setItem(USER_KEY, JSON.stringify(res.user));
    setUser(res.user);
  };

  const login = async (phone: string, password: string, preferShopId?: number) => {
    let res = await api.post<{ access_token: string; user: User }>('/auth/login', { phone, password });
    const target = res.user.shops?.find((s) => s.id === preferShopId && s.active !== false);
    if (target && res.user.business.id !== target.id) {
      await setToken(res.access_token);
      res = await api.post<{ access_token: string; user: User }>('/auth/switch', { business_id: target.id });
    }
    await handle(res);
  };
  const register = async (data: Record<string, string>) => handle(await api.post('/auth/register', data));
  const switchShop = async (businessId: number) => {
    const res = await api.post<{ access_token: string; user: User }>('/auth/switch', { business_id: businessId });
    await clearShopCache();
    await handle(res);
  };
  const createShop = async (data: { business_name: string; business_type: string; address?: string }) => {
    const res = await api.post<{ access_token: string; user: User }>('/auth/shops', data);
    await clearShopCache();
    await handle(res);
  };

  return (
    <Ctx.Provider value={{ user, ready, login, register, logout, switchShop, createShop, signInWith: handle }}>{children}</Ctx.Provider>
  );
}

export function useAuth() {
  const c = useContext(Ctx);
  if (!c) throw new Error('AuthProvider missing');
  return c;
}
