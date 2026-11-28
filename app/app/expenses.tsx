import { useState } from 'react';

import { api, Expense } from '../src/api';
import { parseNum, useI18n } from '../src/i18n';
import { Button, Card, Chips, Empty, Field, H, Muted, notify, Row, Screen, useErrorMessage, useLoad } from '../src/ui';

export default function Expenses() {
  const { t, money } = useI18n();
  const err = useErrorMessage();
  const [list, reload] = useLoad(() => api.get<Expense[]>('/expenses'));
  const [category, setCategory] = useState('other');
  const [amount, setAmount] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const cats = t.expenseCats as Record<string, string>;

  const save = async () => {
    const a = parseNum(amount);
    if (a <= 0) return notify(t.required);
    setBusy(true);
    try {
      await api.post('/expenses', { category, amount: a, note: note || null });
      setAmount(''); setNote('');
      reload();
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Card>
        <H>{t.newExpense}</H>
        <Muted>{t.category}</Muted>
        <Chips value={category} onChange={setCategory} options={Object.entries(cats).map(([value, label]) => ({ value, label }))} />
        <Field label={t.amount} value={amount} onChangeText={setAmount} keyboardType="decimal-pad" />
        <Field label={t.note} value={note} onChangeText={setNote} />
        <Button title={t.save} onPress={save} loading={busy} />
      </Card>
      <Card>
        <H>{t.history}</H>
        {(list ?? []).length === 0 ? <Empty /> : list!.map((e) => (
          <Row key={e.id} left={cats[e.category] ?? e.category} sub={`${e.expense_date}${e.note ? ` · ${e.note}` : ''}`} right={money(e.amount)} />
        ))}
      </Card>
    </Screen>
  );
}
