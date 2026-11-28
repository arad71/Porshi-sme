import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';

// Mobile builds: set EXPO_PUBLIC_API_URL to the public server, e.g. https://hisabkhata.example.com/api
// (in eas.json for store/APK builds, or app/.env for a phone on your Wi-Fi during development).
// Android emulator reaches the host machine at 10.0.2.2.
function defaultUrl() {
  if (Platform.OS === 'web') {
    // Hosted website: API lives on the same domain at /api. Expo dev server (port 8081): local backend.
    return typeof window !== 'undefined' && window.location.port === '8081' ? 'http://localhost:8000/api' : '/api';
  }
  return Platform.OS === 'android' ? 'http://10.0.2.2:8000/api' : 'http://localhost:8000/api';
}
const DEFAULT_URL = defaultUrl();
export const API_URL = process.env.EXPO_PUBLIC_API_URL ?? DEFAULT_URL;

const TOKEN_KEY = 'sme.token';
let token: string | null = null;
let onUnauthorized: (() => void) | null = null;

export async function loadToken() {
  token = await AsyncStorage.getItem(TOKEN_KEY);
  return token;
}
export async function setToken(t: string | null) {
  token = t;
  if (t) await AsyncStorage.setItem(TOKEN_KEY, t);
  else await AsyncStorage.removeItem(TOKEN_KEY);
}
export function getToken() {
  return token;
}
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, 'network');
  }
  if (res.status === 401 && token) onUnauthorized?.();
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === 'string' ? data.detail : 'error';
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body),
  put: <T>(path: string, body?: unknown) => request<T>('PUT', path, body),
  del: <T>(path: string) => request<T>('DELETE', path),
};

// ---- types (decimals arrive as strings from the API) ----
export type Num = string | number;
export interface Business { id: number; name: string; business_type: string; address: string | null; plan: string }
export interface Shop { id: number; name: string; business_type: string; address: string | null; plan: string; role: string; active?: boolean }
/** role and business describe the active shop; shops lists every shop this login can open */
export interface User {
  id: number; name: string; phone: string; role: string; business: Business; shops?: Shop[];
  must_change_password?: boolean;
}
export interface Member { user_id: number; name: string; phone: string; role: string }
export interface Product {
  id: number; name: string; sku: string | null; unit: string;
  cost_price: Num; sale_price: Num; stock_qty: Num; low_stock_threshold: Num; active: boolean; show_online?: boolean;
}
export interface Party { id: number; name: string; phone: string | null; address: string | null; balance: Num }
export interface Payment { id: number; amount: Num; method: string; note: string | null; payment_date: string }
export interface SaleItem { product_id: number; product_name: string; qty: Num; unit_price: Num; line_total: Num }
export interface Sale {
  id: number; invoice_no: string; customer_id: number | null; sale_date: string;
  customer: { id: number; name: string; phone: string | null; balance: Num } | null;
  subtotal: Num; discount: Num; total: Num; paid: Num; due: Num; items: SaleItem[];
}
export interface Expense { id: number; category: string; amount: Num; note: string | null; expense_date: string }
export interface Dashboard {
  today_sales: Num; today_expenses: Num; today_collected: Num;
  month_sales: Num; month_expenses: Num; month_gross_profit: Num;
  receivables: Num; payables: Num; low_stock_count: number; new_orders?: number;
  last_7_days: { day: string; sales: Num }[];
  top_products: { product_id: number; name: string; qty: Num; revenue: Num }[];
}

export interface Site {
  slug: string; custom_domain: string | null; enabled: boolean; accept_orders: boolean;
  about: string | null; phone: string | null; whatsapp: string | null; hours: string | null; color: string;
  url: string; custom_url: string | null; server_ip_hint: string | null;
}
export interface OrderItem { product_id: number; product_name: string; qty: Num; unit_price: Num; line_total: Num }
export interface Order {
  id: number; order_no: number; customer_name: string; phone: string; address: string | null; note: string | null;
  total: Num; status: 'new' | 'accepted' | 'rejected' | 'completed'; sale_id: number | null; created_at: string; items: OrderItem[];
}
export interface AuditEntry { id: number; user_name: string | null; action: string; entity_id: number | null; detail: string | null; ip: string | null; created_at: string }
export interface TokenRes { access_token: string; user: User }
/** Website address (privacy page etc.): same domain as the API. */
export const SITE_URL = API_URL.startsWith('http') ? API_URL.replace(/\/api\/?$/, '') : '';
