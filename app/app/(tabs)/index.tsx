import { router } from 'expo-router';
import { Pressable, RefreshControl, ScrollView, Text, View } from 'react-native';

import { Dashboard } from '../../src/api';
import { cachedGet } from '../../src/offline';
import { SyncBanner } from '../../src/sync-banner';
import { useAuth } from '../../src/auth';
import { toBnDigits, useI18n } from '../../src/i18n';
import { Button, Card, colors, H, Row, s, Stat, useLoad } from '../../src/ui';

function WeekChart({ points }: { points: Dashboard['last_7_days'] }) {
  const { lang, money } = useI18n();
  const max = Math.max(1, ...points.map((p) => Number(p.sales)));
  return (
    <View style={{ flexDirection: 'row', alignItems: 'flex-end', height: 140, gap: 6 }}>
      {points.map((p) => {
        const v = Number(p.sales);
        const day = p.day.slice(8, 10);
        return (
          <View key={p.day} style={{ flex: 1, alignItems: 'center' }} accessibilityLabel={`${p.day}: ${money(v)}`}>
            <View style={{ width: '70%', height: Math.max(2, (v / max) * 110), backgroundColor: colors.primary, borderRadius: 4 }} />
            <Text style={[s.muted, { marginTop: 4 }]}>{lang === 'bn' ? toBnDigits(day) : day}</Text>
          </View>
        );
      })}
    </View>
  );
}

export default function Home() {
  const { t, money, num } = useI18n();
  const { user } = useAuth();
  const [d, reload, loading] = useLoad(() => cachedGet<Dashboard>('/dashboard'));

  return (
    <ScrollView style={{ backgroundColor: colors.bg }} refreshControl={<RefreshControl refreshing={loading} onRefresh={reload} />}>
      <View style={s.inner}>
        <Pressable onPress={() => router.push('/shops')} accessibilityRole="button" accessibilityLabel={t.switchShop}
          style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
          <Text style={{ fontSize: 20, fontWeight: '800', color: colors.text, flexShrink: 1 }}>{user?.business.name}</Text>
          {(user?.shops?.length ?? 1) > 1 && <Text style={{ color: colors.primary, fontWeight: '700' }}>▾ {t.switchShop}</Text>}
        </Pressable>
        <SyncBanner />
        <Button title={`+ ${t.newSale}`} onPress={() => router.navigate('/sell')} />
        {d && (
          <>
            <View style={s.grid}>
              <Stat label={t.todaySales} value={money(d.today_sales)} tone="good" />
              <Stat label={t.todayCash} value={money(d.today_collected)} />
              <Stat label={t.todayExpenses} value={money(d.today_expenses)} />
              <Stat label={t.receivables} value={money(d.receivables)} tone={Number(d.receivables) > 0 ? 'warn' : undefined} />
            </View>
            {(d.new_orders ?? 0) > 0 && (
              <Card style={{ backgroundColor: colors.primarySoft }}>
                <Row left={`🛍 ${t.newOrders}: ${num(d.new_orders ?? 0)}`} right="›" onPress={() => router.push('/orders')} />
              </Card>
            )}
            {d.low_stock_count > 0 && (
              <Card style={{ backgroundColor: colors.dangerSoft }}>
                <Row left={`⚠ ${t.lowStock}: ${num(d.low_stock_count).replace(/\.\d+$/, '')}`} right="›"
                  onPress={() => router.navigate('/products?low=1')} />
              </Card>
            )}
            <Card>
              <H>{t.last7}</H>
              <WeekChart points={d.last_7_days} />
            </Card>
            <View style={s.grid}>
              <Stat label={t.monthSales} value={money(d.month_sales)} />
              <Stat label={t.monthProfit} value={money(d.month_gross_profit)} />
              <Stat label={t.monthExpenses} value={money(d.month_expenses)} />
              <Stat label={t.payables} value={money(d.payables)} />
            </View>
            <Card>
              <H>{t.topProducts}</H>
              {d.top_products.length === 0 ? <Text style={s.muted}>{t.noData}</Text> :
                d.top_products.map((p) => <Row key={p.product_id} left={p.name} sub={`${t.qty}: ${num(p.qty)}`} right={money(p.revenue)} />)}
            </Card>
          </>
        )}
      </View>
    </ScrollView>
  );
}
