/**
 * Offline support.
 *  - cachedGet: remembers the last good response for a GET, used when the network is down.
 *  - Sales queue: sales made offline are stored on the device with a unique client_ref and
 *    re-sent until the server accepts them. The server de-duplicates by client_ref, so a retry
 *    after a dropped connection never creates a double sale.
 */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, ReactNode, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { AppState } from 'react-native';

import { api, ApiError, Party, Product } from './api';
import { useAuth } from './auth';

const CACHE_PREFIX = 'sme.cache:';
const QUEUE_KEY = 'sme.queue';
const SYNC_EVERY_MS = 30_000;

// ---------------- cache ----------------
export async function cachedGet<T>(path: string): Promise<T> {
  try {
    const data = await api.get<T>(path);
    AsyncStorage.setItem(CACHE_PREFIX + path, JSON.stringify(data)).catch(() => {});
    return data;
  } catch (e) {
    if (e instanceof ApiError && e.status === 0) {
      const raw = await AsyncStorage.getItem(CACHE_PREFIX + path);
      if (raw) return JSON.parse(raw) as T;
    }
    throw e;
  }
}

async function patchCache<T>(path: string, fn: (v: T) => T) {
  const raw = await AsyncStorage.getItem(CACHE_PREFIX + path);
  if (raw) await AsyncStorage.setItem(CACHE_PREFIX + path, JSON.stringify(fn(JSON.parse(raw))));
}

export async function clearCache() {
  const keys = (await AsyncStorage.getAllKeys()).filter((k) => k.startsWith(CACHE_PREFIX));
  await AsyncStorage.multiRemove(keys);
}

// ---------------- queue ----------------
export interface SaleBody {
  client_ref: string; customer_id: number | null; order_id?: number | null; sale_date: string; discount: number; paid: number | null; // null = paid in full
  items: { product_id: number; qty: number; price: number }[];
}
export interface QueuedSale {
  business_id: number;
  body: SaleBody;
  total: number;
  customer_name: string | null;
  created_at: string;
  error?: string; // set when the server rejected it (needs a human); network errors are just retried
}

export function newClientRef() {
  const rand = Math.random().toString(36).slice(2, 10) + Math.random().toString(36).slice(2, 10);
  return `${Date.now().toString(36)}-${rand}`;
}

export function localDate() {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

async function readQueue(): Promise<QueuedSale[]> {
  try {
    return JSON.parse((await AsyncStorage.getItem(QUEUE_KEY)) ?? '[]');
  } catch {
    return [];
  }
}
async function writeQueue(q: QueuedSale[]) {
  await AsyncStorage.setItem(QUEUE_KEY, JSON.stringify(q));
}

interface SyncState {
  queue: QueuedSale[];        // this business only
  pending: number;
  failed: number;
  syncing: boolean;
  lastError: 'offline' | null;
  enqueueSale: (body: SaleBody, total: number, customer: Party | null) => Promise<void>;
  syncNow: () => Promise<void>;
  discard: (clientRef: string) => Promise<void>;
  retryFailed: () => Promise<void>;
}

const Ctx = createContext<SyncState | null>(null);

export function SyncProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const bid = user?.business.id;
  const [all, setAll] = useState<QueuedSale[]>([]);
  const [syncing, setSyncing] = useState(false);
  const [lastError, setLastError] = useState<'offline' | null>(null);
  const running = useRef(false);

  const refresh = useCallback(async () => setAll(await readQueue()), []);

  const syncNow = useCallback(async () => {
    if (running.current || !bid) return;
    running.current = true;
    setSyncing(true);
    try {
      let q = await readQueue();
      for (const item of q.filter((i) => i.business_id === bid && !i.error)) {
        try {
          await api.post('/sales', item.body);
          q = (await readQueue()).filter((i) => i.body.client_ref !== item.body.client_ref);
          await writeQueue(q);
          setLastError(null);
        } catch (e) {
          if (e instanceof ApiError && e.status === 0) {
            setLastError('offline');
            break; // still offline; try again later
          }
          if (e instanceof ApiError && e.status >= 400 && e.status < 500 && e.status !== 401) {
            q = (await readQueue()).map((i) => (i.body.client_ref === item.body.client_ref ? { ...i, error: e.message } : i));
            await writeQueue(q);
          } else {
            break; // 5xx / auth: leave queued
          }
        }
      }
    } finally {
      running.current = false;
      setSyncing(false);
      await refresh();
    }
  }, [bid, refresh]);

  useEffect(() => {
    refresh();
    syncNow();
    const timer = setInterval(syncNow, SYNC_EVERY_MS);
    const sub = AppState.addEventListener('change', (st) => st === 'active' && syncNow());
    return () => {
      clearInterval(timer);
      sub.remove();
    };
  }, [syncNow, refresh]);

  const enqueueSale = useCallback(
    async (body: SaleBody, total: number, customer: Party | null) => {
      if (!bid) return;
      const q = await readQueue();
      q.push({ business_id: bid, body, total, customer_name: customer?.name ?? null, created_at: new Date().toISOString() });
      await writeQueue(q);
      // keep cached screens consistent while offline
      await patchCache<Product[]>('/products', (ps) =>
        ps.map((p) => {
          const line = body.items.find((l) => l.product_id === p.id);
          return line ? { ...p, stock_qty: Number(p.stock_qty) - line.qty } : p;
        }),
      );
      const due = body.paid === null ? 0 : total - body.paid;
      if (customer && due > 0) {
        await patchCache<Party[]>('/customers', (cs) =>
          cs.map((c) => (c.id === customer.id ? { ...c, balance: Number(c.balance) + due } : c)),
        );
      }
      setLastError('offline');
      await refresh();
    },
    [bid, refresh],
  );

  const discard = useCallback(async (ref: string) => {
    await writeQueue((await readQueue()).filter((i) => i.body.client_ref !== ref));
    await refresh();
  }, [refresh]);

  const retryFailed = useCallback(async () => {
    await writeQueue((await readQueue()).map((i) => (i.business_id === bid ? { ...i, error: undefined } : i)));
    await syncNow();
  }, [bid, syncNow]);

  const queue = all.filter((i) => i.business_id === bid);
  return (
    <Ctx.Provider value={{
      queue, pending: queue.filter((i) => !i.error).length, failed: queue.filter((i) => i.error).length,
      syncing, lastError, enqueueSale, syncNow, discard, retryFailed,
    }}>
      {children}
    </Ctx.Provider>
  );
}

export function useSync() {
  const c = useContext(Ctx);
  if (!c) throw new Error('SyncProvider missing');
  return c;
}
