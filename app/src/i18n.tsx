import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from 'react';

export type Lang = 'bn' | 'en';

const en = {
  appName: 'Hisab Khata',
  tagline: 'Simple accounts for your shop',
  login: 'Log in', register: 'Create account', logout: 'Log out',
  phone: 'Mobile number', password: 'Password', yourName: 'Your name',
  businessName: 'Shop / business name', businessType: 'Business type', address: 'Address',
  noAccount: 'New here? Create an account', haveAccount: 'Already have an account? Log in',
  dashboard: 'Home', sell: 'Sell', products: 'Products', customers: 'Customers', more: 'More',
  todaySales: "Today's sales", todayCash: 'Cash in today', todayExpenses: "Today's expenses",
  monthSales: 'This month sales', monthProfit: 'Gross profit (month)', monthExpenses: 'Month expenses',
  receivables: 'Customers owe (baki)', payables: 'You owe suppliers', lowStock: 'Low stock items',
  last7: 'Last 7 days', topProducts: 'Top products this month',
  search: 'Search…', add: 'Add', save: 'Save', cancel: 'Cancel', edit: 'Edit', delete: 'Delete',
  name: 'Name', sku: 'Code / SKU', unit: 'Unit', costPrice: 'Buying price', salePrice: 'Selling price',
  stock: 'Stock', lowStockAlert: 'Alert when stock below', openingStock: 'Opening stock',
  newProduct: 'New product', editProduct: 'Edit product',
  cart: 'Cart', emptyCart: 'Tap a product to add it', total: 'Total', subtotal: 'Subtotal',
  discount: 'Discount', paid: 'Paid now', due: 'Due (baki)', customer: 'Customer',
  walkIn: 'Walk-in customer (cash)', chooseCustomer: 'Choose customer', completeSale: 'Complete sale',
  saleDone: 'Sale saved', invoice: 'Invoice', share: 'Share', newSale: 'New sale',
  collect: 'Collect payment', amount: 'Amount', method: 'Method', note: 'Note',
  newCustomer: 'New customer', openingBalance: 'Opening due', balance: 'Due',
  history: 'History', salesHistory: 'Sales history', noData: 'Nothing here yet',
  suppliers: 'Suppliers', newSupplier: 'New supplier', paySupplier: 'Pay supplier',
  purchases: 'Purchases', newPurchase: 'New purchase (stock in)', supplier: 'Supplier',
  noSupplier: 'No supplier (cash)', savePurchase: 'Save purchase', unitCost: 'Unit cost',
  expenses: 'Expenses', newExpense: 'New expense', category: 'Category',
  language: 'Language', settings: 'Settings', qty: 'Qty',
  networkError: 'Cannot reach server. Check internet.', error: 'Something went wrong',
  required: 'Please fill required fields',
  savedOffline: 'No internet. Sale saved on this phone and will sync automatically.',
  pendingSync: 'sales waiting to sync', failedSync: 'sales could not sync', syncNow: 'Sync now',
  offlineQueue: 'Offline sales', discard: 'Discard', retry: 'Retry', synced: 'Synced',
  offlineMode: 'Offline: showing saved data', confirmDiscard: 'Discard this sale permanently?',
  pendingInvoice: 'Pending (offline)',
  smsReminder: 'Due reminder', smsPhone: 'SMS from my phone', smsAuto: 'Send auto SMS',
  remindAll: 'SMS reminder to all with due', remindAllConfirm: 'Send a due reminder SMS to every customer with baki? This uses your SMS quota.',
  smsSent: 'Sent', smsSkipped: 'Skipped', smsFailed: 'Failed', smsLeft: 'SMS left this month',
  website: 'Website', myWebsite: 'My shop website', onlineOrders: 'Online orders', newOrders: 'New online orders',
  webAddress: 'Web address', siteOn: 'Website is on', acceptOrders: 'Take orders on the website', aboutShop: 'About the shop',
  whatsapp: 'WhatsApp number', hours: 'Opening hours', colour: 'Colour', ownDomain: 'Your own domain (optional)',
  ownDomainHelp: 'Bought a domain? At your domain company, add two A records — @ and www — pointing to', ownDomainHelp2: 'The secure (https) certificate is set up automatically within a few minutes.',
  openSite: 'Open website', shareSite: 'Share link', saved: 'Saved', available: 'Available', showOnline: 'Show on website',
  statusNew: 'New', statusAccepted: 'Accepted', statusRejected: 'Rejected', statusCompleted: 'Sold', all: 'All',
  accept: 'Accept', reject: 'Reject', makeSale: 'Make sale from this order', callCustomer: 'Call customer', orderNo: 'Order',
  fromOrder: 'From online order', checkTip: 'Check stock and price, then complete the sale.',
  poweredBy: 'Runs on Hisab Khata', shopLogin: 'Owner & staff login',
  newShopContact: 'New shops are opened by the Hisab Khata team. Call or WhatsApp us and we will set up your shop and login.',
  firstPasswordTitle: 'Choose your own password', firstPasswordText: 'You logged in with a password from the Hisab Khata team. Choose your own password to continue.',
  suspended: 'Suspended', shopSuspendedMsg: 'This shop is suspended. Please contact the Hisab Khata team.',
  security: 'Security & data', changePassword: 'Change password', currentPassword: 'Current password', newPassword: 'New password',
  confirmPassword: 'New password again', passwordMismatch: 'The two new passwords are different', passwordChanged: 'Password changed. Other devices have been logged out.',
  logoutAll: 'Log out on all devices', logoutAllConfirm: 'Log out of Hisab Khata on every phone and computer, including this one?',
  forgot: 'Forgot password?', sendCode: 'Send code by SMS', codeSent: 'If this number has an account, a 6-digit code was sent by SMS. It works for 10 minutes.',
  code: 'Code from SMS', resetPassword: 'Set new password', tooMany: 'Too many attempts. Please wait 15 minutes and try again.',
  activity: 'Activity log', loadMore: 'Load more', exportData: 'Download all data', exportHint: 'All your records as Excel-readable CSV files in one zip.',
  deleteShop: 'Delete this shop', deleteWarn: 'This permanently deletes the shop and ALL its products, sales, customers, dues and orders. It cannot be undone. Download your data first.',
  typeShopName: 'Type the shop name to confirm', deleteConfirm: 'Delete permanently? This cannot be undone.', shopDeleted: 'Shop deleted',
  privacy: 'Privacy policy', agreePrivacy: 'By creating an account you agree to the privacy policy.',
  myShops: 'My shops', switchShop: 'Switch shop', newShop: 'New shop', addShop: 'Add another shop',
  current: 'Open now', owner: 'Owner', staffRole: 'Staff', staff: 'Staff', addStaff: 'Add staff',
  staffHint: 'If this number already has a Hisab Khata account, they keep their own password and get access to this shop too.',
  passwordNewOnly: 'Password (only for a new account)', remove: 'Remove', confirmRemove: 'Remove this person\'s access to this shop?',
  shopCreated: 'New shop opened', switched: 'Switched to',
  downloadApp: '📱 Download the mobile app',
  print: 'Print', pdf: 'Save / share PDF', totalDueNow: 'Total due now', thanks: 'Thank you, come again!',
  cash: 'Cash', bkash: 'bKash', nagad: 'Nagad', bank: 'Bank',
  expenseCats: { rent: 'Rent', salary: 'Salary', electricity: 'Electricity', transport: 'Transport', food: 'Food/Tea', other: 'Other' },
  bizTypes: { retail: 'Retail shop', wholesale: 'Wholesale', hardware: 'Hardware/Electrical', agri: 'Agri supplies', clothing: 'Clothing', restaurant: 'Restaurant', pharmacy: 'Pharmacy', other: 'Other' },
};

type Dict = typeof en;

const bn: Dict = {
  appName: 'হিসাব খাতা',
  tagline: 'আপনার দোকানের সহজ হিসাব',
  login: 'লগইন', register: 'অ্যাকাউন্ট খুলুন', logout: 'লগআউট',
  phone: 'মোবাইল নম্বর', password: 'পাসওয়ার্ড', yourName: 'আপনার নাম',
  businessName: 'দোকান / ব্যবসার নাম', businessType: 'ব্যবসার ধরন', address: 'ঠিকানা',
  noAccount: 'নতুন? অ্যাকাউন্ট খুলুন', haveAccount: 'অ্যাকাউন্ট আছে? লগইন করুন',
  dashboard: 'হোম', sell: 'বিক্রি', products: 'পণ্য', customers: 'কাস্টমার', more: 'আরও',
  todaySales: 'আজকের বিক্রি', todayCash: 'আজ নগদ আদায়', todayExpenses: 'আজকের খরচ',
  monthSales: 'এই মাসের বিক্রি', monthProfit: 'মাসের মোট লাভ', monthExpenses: 'মাসের খরচ',
  receivables: 'কাস্টমারের বাকি', payables: 'সাপ্লায়ারকে দেনা', lowStock: 'স্টক কম',
  last7: 'গত ৭ দিন', topProducts: 'এই মাসের সেরা পণ্য',
  search: 'খুঁজুন…', add: 'যোগ করুন', save: 'সেভ করুন', cancel: 'বাতিল', edit: 'এডিট', delete: 'মুছুন',
  name: 'নাম', sku: 'কোড', unit: 'একক', costPrice: 'ক্রয় মূল্য', salePrice: 'বিক্রয় মূল্য',
  stock: 'স্টক', lowStockAlert: 'স্টক এর নিচে গেলে সতর্ক করুন', openingStock: 'শুরুর স্টক',
  newProduct: 'নতুন পণ্য', editProduct: 'পণ্য এডিট',
  cart: 'কার্ট', emptyCart: 'পণ্যে ট্যাপ করে যোগ করুন', total: 'মোট', subtotal: 'উপমোট',
  discount: 'ছাড়', paid: 'এখন জমা', due: 'বাকি', customer: 'কাস্টমার',
  walkIn: 'সাধারণ কাস্টমার (নগদ)', chooseCustomer: 'কাস্টমার বাছাই', completeSale: 'বিক্রি সম্পন্ন',
  saleDone: 'বিক্রি সেভ হয়েছে', invoice: 'মেমো', share: 'শেয়ার', newSale: 'নতুন বিক্রি',
  collect: 'বাকি আদায়', amount: 'টাকা', method: 'মাধ্যম', note: 'নোট',
  newCustomer: 'নতুন কাস্টমার', openingBalance: 'আগের বাকি', balance: 'বাকি',
  history: 'ইতিহাস', salesHistory: 'বিক্রির ইতিহাস', noData: 'এখনো কিছু নেই',
  suppliers: 'সাপ্লায়ার', newSupplier: 'নতুন সাপ্লায়ার', paySupplier: 'সাপ্লায়ারকে পরিশোধ',
  purchases: 'ক্রয়', newPurchase: 'নতুন ক্রয় (মাল তোলা)', supplier: 'সাপ্লায়ার',
  noSupplier: 'সাপ্লায়ার ছাড়া (নগদ)', savePurchase: 'ক্রয় সেভ করুন', unitCost: 'প্রতি একক দাম',
  expenses: 'খরচ', newExpense: 'নতুন খরচ', category: 'খাত',
  language: 'ভাষা', settings: 'সেটিংস', qty: 'পরিমাণ',
  networkError: 'সার্ভারে যোগাযোগ হচ্ছে না। ইন্টারনেট দেখুন।', error: 'কিছু একটা সমস্যা হয়েছে',
  required: 'প্রয়োজনীয় ঘর পূরণ করুন',
  savedOffline: 'ইন্টারনেট নেই। বিক্রি ফোনে সেভ হয়েছে, নেট এলে নিজে থেকে সিঙ্ক হবে।',
  pendingSync: 'টি বিক্রি সিঙ্কের অপেক্ষায়', failedSync: 'টি বিক্রি সিঙ্ক হয়নি', syncNow: 'এখন সিঙ্ক করুন',
  offlineQueue: 'অফলাইন বিক্রি', discard: 'বাদ দিন', retry: 'আবার চেষ্টা', synced: 'সিঙ্ক হয়েছে',
  offlineMode: 'অফলাইন: সেভ করা তথ্য দেখাচ্ছে', confirmDiscard: 'এই বিক্রিটি একেবারে বাদ দেবেন?',
  pendingInvoice: 'অপেক্ষমাণ (অফলাইন)',
  smsReminder: 'বাকির রিমাইন্ডার', smsPhone: 'নিজের ফোন থেকে SMS', smsAuto: 'অটো SMS পাঠান',
  remindAll: 'সব বাকিদারকে SMS', remindAllConfirm: 'যাদের বাকি আছে সবাইকে রিমাইন্ডার SMS পাঠাবেন? এতে আপনার SMS কোটা খরচ হবে।',
  smsSent: 'পাঠানো হয়েছে', smsSkipped: 'বাদ পড়েছে', smsFailed: 'ব্যর্থ', smsLeft: 'এই মাসে বাকি SMS',
  website: 'ওয়েবসাইট', myWebsite: 'আমার দোকানের ওয়েবসাইট', onlineOrders: 'অনলাইন অর্ডার', newOrders: 'নতুন অনলাইন অর্ডার',
  webAddress: 'ওয়েব ঠিকানা', siteOn: 'ওয়েবসাইট চালু', acceptOrders: 'ওয়েবসাইটে অর্ডার নিন', aboutShop: 'দোকান সম্পর্কে',
  whatsapp: 'হোয়াটসঅ্যাপ নম্বর', hours: 'খোলার সময়', colour: 'রং', ownDomain: 'নিজের ডোমেইন (ঐচ্ছিক)',
  ownDomainHelp: 'নিজের ডোমেইন কিনে থাকলে ডোমেইন কোম্পানির প্যানেলে দুটি A রেকর্ড যোগ করুন — @ এবং www — এই আইপিতে:', ownDomainHelp2: 'কয়েক মিনিটের মধ্যে নিরাপদ (https) সার্টিফিকেট নিজে থেকেই চালু হবে।',
  openSite: 'ওয়েবসাইট দেখুন', shareSite: 'লিংক শেয়ার', saved: 'সেভ হয়েছে', available: 'পাওয়া যাচ্ছে', showOnline: 'ওয়েবসাইটে দেখান',
  statusNew: 'নতুন', statusAccepted: 'গৃহীত', statusRejected: 'বাতিল', statusCompleted: 'বিক্রি হয়েছে', all: 'সব',
  accept: 'গ্রহণ করুন', reject: 'বাতিল করুন', makeSale: 'এই অর্ডার থেকে বিক্রি করুন', callCustomer: 'কাস্টমারকে কল', orderNo: 'অর্ডার',
  fromOrder: 'অনলাইন অর্ডার থেকে', checkTip: 'স্টক ও দাম মিলিয়ে বিক্রি সম্পন্ন করুন।',
  poweredBy: 'হিসাব খাতা দিয়ে চালিত', shopLogin: 'মালিক ও কর্মচারীদের লগইন',
  newShopContact: 'নতুন দোকান হিসাব খাতা টিম চালু করে দেয়। ফোন বা হোয়াটসঅ্যাপ করুন — আমরা আপনার দোকান ও লগইন সেটআপ করে দেব।',
  firstPasswordTitle: 'নিজের পাসওয়ার্ড বেছে নিন', firstPasswordText: 'আপনি হিসাব খাতা টিমের দেওয়া পাসওয়ার্ড দিয়ে লগইন করেছেন। চালিয়ে যেতে নিজের একটি পাসওয়ার্ড বেছে নিন।',
  suspended: 'স্থগিত', shopSuspendedMsg: 'এই দোকান স্থগিত আছে। হিসাব খাতা টিমের সাথে যোগাযোগ করুন।',
  security: 'নিরাপত্তা ও তথ্য', changePassword: 'পাসওয়ার্ড বদলান', currentPassword: 'বর্তমান পাসওয়ার্ড', newPassword: 'নতুন পাসওয়ার্ড',
  confirmPassword: 'নতুন পাসওয়ার্ড আবার', passwordMismatch: 'দুটি নতুন পাসওয়ার্ড মিলছে না', passwordChanged: 'পাসওয়ার্ড বদলানো হয়েছে। অন্য সব ডিভাইস থেকে লগআউট হয়েছে।',
  logoutAll: 'সব ডিভাইস থেকে লগআউট', logoutAllConfirm: 'এই ফোনসহ সব ফোন ও কম্পিউটার থেকে লগআউট করবেন?',
  forgot: 'পাসওয়ার্ড ভুলে গেছেন?', sendCode: 'SMS-এ কোড পাঠান', codeSent: 'এই নম্বরে অ্যাকাউন্ট থাকলে ৬ সংখ্যার একটি কোড SMS-এ পাঠানো হয়েছে। ১০ মিনিট কাজ করবে।',
  code: 'SMS-এর কোড', resetPassword: 'নতুন পাসওয়ার্ড সেট করুন', tooMany: 'অনেকবার চেষ্টা হয়েছে। ১৫ মিনিট পরে আবার চেষ্টা করুন।',
  activity: 'কার্যকলাপের লগ', loadMore: 'আরও দেখুন', exportData: 'সব তথ্য ডাউনলোড', exportHint: 'আপনার সব হিসাব Excel-এ খোলা যায় এমন CSV ফাইলে, একটি zip-এ।',
  deleteShop: 'এই দোকান মুছে ফেলুন', deleteWarn: 'এতে দোকান এবং এর সব পণ্য, বিক্রি, কাস্টমার, বাকি ও অর্ডার চিরতরে মুছে যাবে। ফেরত আনা যাবে না। আগে তথ্য ডাউনলোড করে রাখুন।',
  typeShopName: 'নিশ্চিত করতে দোকানের নাম লিখুন', deleteConfirm: 'চিরতরে মুছে ফেলবেন? এটি ফেরানো যাবে না।', shopDeleted: 'দোকান মুছে ফেলা হয়েছে',
  privacy: 'গোপনীয়তা নীতি', agreePrivacy: 'অ্যাকাউন্ট খুলে আপনি গোপনীয়তা নীতিতে সম্মত হচ্ছেন।',
  myShops: 'আমার দোকানসমূহ', switchShop: 'দোকান বদলান', newShop: 'নতুন দোকান', addShop: 'আরেকটি দোকান যোগ করুন',
  current: 'এখন খোলা', owner: 'মালিক', staffRole: 'কর্মচারী', staff: 'কর্মচারী', addStaff: 'কর্মচারী যোগ করুন',
  staffHint: 'এই নম্বরে আগে থেকেই হিসাব খাতা অ্যাকাউন্ট থাকলে তার নিজের পাসওয়ার্ডই থাকবে, শুধু এই দোকানের অনুমতি যোগ হবে।',
  passwordNewOnly: 'পাসওয়ার্ড (শুধু নতুন অ্যাকাউন্টের জন্য)', remove: 'সরিয়ে দিন', confirmRemove: 'এই দোকান থেকে তার অনুমতি সরিয়ে দেবেন?',
  shopCreated: 'নতুন দোকান খোলা হয়েছে', switched: 'এখন খোলা:',
  downloadApp: '📱 মোবাইল অ্যাপ ডাউনলোড করুন',
  print: 'প্রিন্ট', pdf: 'PDF সেভ / শেয়ার', totalDueNow: 'বর্তমান মোট বাকি', thanks: 'ধন্যবাদ, আবার আসবেন!',
  cash: 'নগদ', bkash: 'বিকাশ', nagad: 'নগদ (Nagad)', bank: 'ব্যাংক',
  expenseCats: { rent: 'ভাড়া', salary: 'বেতন', electricity: 'বিদ্যুৎ', transport: 'যাতায়াত', food: 'চা-নাস্তা', other: 'অন্যান্য' },
  bizTypes: { retail: 'খুচরা দোকান', wholesale: 'পাইকারি', hardware: 'হার্ডওয়্যার/ইলেকট্রিক', agri: 'কৃষি উপকরণ', clothing: 'কাপড়', restaurant: 'রেস্টুরেন্ট', pharmacy: 'ফার্মেসি', other: 'অন্যান্য' },
};

const dicts: Record<Lang, Dict> = { bn, en };
const BN_DIGITS = '০১২৩৪৫৬৭৮৯';

export function toBnDigits(s: string) {
  return s.replace(/\d/g, (d) => BN_DIGITS[Number(d)]);
}

/** South-Asian grouping: 1,23,456.50 */
export function groupIndian(n: number, decimals: number) {
  const neg = n < 0;
  const [int, frac] = Math.abs(n).toFixed(decimals).split('.');
  const last3 = int.slice(-3);
  const rest = int.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ',');
  const out = (rest ? `${rest},` : '') + last3 + (frac && Number(frac) !== 0 ? `.${frac}` : '');
  return (neg ? '-' : '') + out;
}

interface I18n {
  lang: Lang;
  t: Dict;
  setLang: (l: Lang) => void;
  money: (v: string | number | null | undefined) => string;
  num: (v: string | number | null | undefined) => string;
}

const Ctx = createContext<I18n | null>(null);
const LANG_KEY = 'sme.lang';

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>('bn');
  useEffect(() => {
    AsyncStorage.getItem(LANG_KEY).then((l) => l && setLangState(l as Lang));
  }, []);
  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    AsyncStorage.setItem(LANG_KEY, l);
  }, []);
  const num = useCallback(
    (v: string | number | null | undefined) => {
      const s = groupIndian(Number(v ?? 0), 2);
      return lang === 'bn' ? toBnDigits(s) : s;
    },
    [lang],
  );
  const money = useCallback((v: string | number | null | undefined) => `৳${num(v)}`, [num]);
  return <Ctx.Provider value={{ lang, t: dicts[lang], setLang, money, num }}>{children}</Ctx.Provider>;
}

export function useI18n() {
  const c = useContext(Ctx);
  if (!c) throw new Error('I18nProvider missing');
  return c;
}

/** Accept Bangla digits typed on a Bangla keyboard. */
export function parseNum(s: string): number {
  const ascii = s.replace(/[০-৯]/g, (d) => String(BN_DIGITS.indexOf(d))).replace(/,/g, '');
  const n = parseFloat(ascii);
  return Number.isFinite(n) ? n : 0;
}

/** Server times are UTC without a zone marker; show them in the device's local time. */
export function localTime(iso: string) {
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`);
  if (Number.isNaN(d.getTime())) return iso.slice(0, 16).replace('T', ' ');
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
