import { useState } from 'react';

import { api, AuditEntry } from '../src/api';
import { localTime, useI18n } from '../src/i18n';
import { Button, Card, Empty, notify, Row, Screen, useErrorMessage, useLoad } from '../src/ui';

const LABELS_BN: Record<string, string> = {
  'sale.create': 'বিক্রি', 'purchase.create': 'ক্রয়', 'expense.create': 'খরচ যোগ', 'expense.delete': 'খরচ মুছেছে',
  'product.create': 'নতুন পণ্য', 'product.update': 'পণ্য/দাম বদল', 'product.delete': 'পণ্য মুছেছে', 'stock.adjust': 'স্টক সমন্বয়',
  'customer.create': 'নতুন কাস্টমার', 'customer.update': 'কাস্টমার বদল', 'supplier.create': 'নতুন সাপ্লায়ার',
  'supplier.update': 'সাপ্লায়ার বদল', 'payment.customer': 'বাকি আদায়', 'payment.supplier': 'সাপ্লায়ারকে পরিশোধ',
  'staff.add': 'কর্মচারী যোগ', 'staff.remove': 'কর্মচারী বাদ', 'website.update': 'ওয়েবসাইট বদল',
  'order.accepted': 'অর্ডার গ্রহণ', 'order.rejected': 'অর্ডার বাতিল', 'order.new': 'অর্ডার আবার নতুন',
  'sms.reminder': 'রিমাইন্ডার SMS', 'data.export': 'তথ্য ডাউনলোড',
};

export default function Activity() {
  const { t, lang } = useI18n();
  const err = useErrorMessage();
  const [first] = useLoad(() => api.get<AuditEntry[]>('/audit?limit=100'));
  const [more, setMore] = useState<AuditEntry[]>([]);
  const [done, setDone] = useState(false);
  const rows = [...(first ?? []), ...more];

  const loadMore = async () => {
    const last = rows[rows.length - 1];
    if (!last) return;
    try {
      const next = await api.get<AuditEntry[]>(`/audit?limit=100&before_id=${last.id}`);
      setMore((m) => [...m, ...next]);
      if (next.length < 100) setDone(true);
    } catch (e) {
      notify(err(e));
    }
  };

  return (
    <Screen>
      <Card>
        {rows.length === 0 ? <Empty /> : rows.map((r) => (
          <Row key={r.id}
            left={`${lang === 'bn' ? LABELS_BN[r.action] ?? r.action : r.action} · ${r.user_name ?? ''}`}
            sub={`${localTime(r.created_at)}${r.detail ? ` · ${r.detail}` : ''}`} />
        ))}
      </Card>
      {rows.length >= 100 && !done && <Button variant="outline" title={t.loadMore} onPress={loadMore} />}
    </Screen>
  );
}
