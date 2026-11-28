import { useEffect, useRef, useState } from 'react';
import { Linking, Pressable, Share, Text, View } from 'react-native';

import { api, Site } from '../src/api';
import { useAuth } from '../src/auth';
import { useI18n } from '../src/i18n';
import { Button, Card, colors, Field, H, Muted, notify, s, Screen, Toggle, useErrorMessage } from '../src/ui';

const COLORS: Record<string, string> = {
  teal: '#0F766E', blue: '#1D4ED8', green: '#15803D', red: '#B91C1C',
  purple: '#7E22CE', orange: '#C2410C', pink: '#BE185D', slate: '#334155',
};

function suggestSlug(name: string, id: number) {
  const latin = name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
  return latin.length >= 3 ? latin.slice(0, 40) : `shop-${id}`;
}

interface Check { slug: string; available: boolean; problem: string | null; url: string }

export default function Website() {
  const { t } = useI18n();
  const err = useErrorMessage();
  const { user } = useAuth();
  const isOwner = user?.role === 'owner';
  const [site, setSite] = useState<Site | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [f, setF] = useState({
    slug: '', custom_domain: '', about: '', phone: '', whatsapp: '', hours: '', color: 'teal', enabled: true, accept_orders: true,
  });
  const [check, setCheck] = useState<Check | null>(null);
  const [busy, setBusy] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    api.get<Site | null>('/site').then((st) => {
      setSite(st);
      if (st) {
        setF({
          slug: st.slug, custom_domain: st.custom_domain ?? '', about: st.about ?? '', phone: st.phone ?? '',
          whatsapp: st.whatsapp ?? '', hours: st.hours ?? '', color: st.color, enabled: st.enabled, accept_orders: st.accept_orders,
        });
      } else if (user) {
        setF((x) => ({ ...x, slug: suggestSlug(user.business.name, user.business.id), phone: user.phone, whatsapp: user.phone }));
      }
      setLoaded(true);
    }).catch((e) => { notify(err(e)); setLoaded(true); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.business.id]);

  // check the web address while typing
  useEffect(() => {
    if (!loaded || !f.slug) return;
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      api.get<Check>(`/site/slug-check?slug=${encodeURIComponent(f.slug)}`).then(setCheck).catch(() => setCheck(null));
    }, 400);
  }, [f.slug, loaded]);

  const set = (k: keyof typeof f) => (v: string | boolean) => setF((x) => ({ ...x, [k]: v }));

  const save = async () => {
    setBusy(true);
    try {
      const saved = await api.put<Site>('/site', {
        ...f, slug: check?.slug ?? f.slug, custom_domain: f.custom_domain.trim() || null,
      });
      setSite(saved);
      setF((x) => ({ ...x, slug: saved.slug, custom_domain: saved.custom_domain ?? '' }));
      notify(t.saved);
    } catch (e) {
      notify(err(e));
    } finally {
      setBusy(false);
    }
  };

  if (!loaded) return <Screen><Muted>…</Muted></Screen>;
  const preview = check?.url ?? site?.url;
  const ip = site?.server_ip_hint;

  return (
    <Screen>
      {site && (
        <Card>
          <H>{t.myWebsite}</H>
          <Text selectable style={{ color: colors.primary, fontWeight: '700', fontSize: 16 }}>{site.url}</Text>
          {site.custom_url && <Text selectable style={{ color: colors.primary, fontWeight: '700', marginTop: 4 }}>{site.custom_url}</Text>}
          {!site.enabled && <Text style={{ color: colors.danger, marginTop: 4 }}>✕ {t.siteOn}</Text>}
          <View style={{ flexDirection: 'row', gap: 10, marginTop: 12 }}>
            <View style={{ flex: 1 }}><Button small title={t.openSite} onPress={() => Linking.openURL(site.custom_url ?? site.url)} /></View>
            <View style={{ flex: 1 }}>
              <Button small variant="outline" title={t.shareSite}
                onPress={() => Share.share({ message: `${user?.business.name}\n${site.custom_url ?? site.url}` }).catch(() => notify(site.url))} />
            </View>
          </View>
        </Card>
      )}

      <Card>
        <Field label={t.webAddress} value={f.slug} onChangeText={(v) => set('slug')(v.toLowerCase())}
          autoCapitalize="none" autoCorrect={false} editable={isOwner} placeholder="rahim-hardware" />
        {preview && <Text style={[s.muted, { marginTop: -6, marginBottom: 6 }]}>{preview}</Text>}
        {check && check.slug !== site?.slug && (
          <Text style={{ color: check.available ? colors.primary : colors.danger, marginBottom: 8 }}>
            {check.available ? `✓ ${t.available}` : check.problem}
          </Text>
        )}
        <Toggle label={t.siteOn} value={f.enabled} onChange={set('enabled')} />
        <Toggle label={t.acceptOrders} value={f.accept_orders} onChange={set('accept_orders')} />
        <Field label={t.aboutShop} value={f.about} onChangeText={set('about')} multiline numberOfLines={3}
          style={{ minHeight: 80, textAlignVertical: 'top' }} />
        <Field label={t.phone} value={f.phone} onChangeText={set('phone')} keyboardType="phone-pad" />
        <Field label={t.whatsapp} value={f.whatsapp} onChangeText={set('whatsapp')} keyboardType="phone-pad" />
        <Field label={t.hours} value={f.hours} onChangeText={set('hours')} placeholder="সকাল ৯টা – রাত ১০টা" />
        <Text style={s.label}>{t.colour}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
          {Object.entries(COLORS).map(([name, hex]) => (
            <Pressable key={name} onPress={() => set('color')(name)} accessibilityRole="radio" accessibilityState={{ checked: f.color === name }}
              accessibilityLabel={name}
              style={{ width: 36, height: 36, borderRadius: 18, backgroundColor: hex, borderWidth: 3,
                borderColor: f.color === name ? colors.text : 'transparent' }} />
          ))}
        </View>
      </Card>

      <Card>
        <Field label={t.ownDomain} value={f.custom_domain} onChangeText={set('custom_domain')} autoCapitalize="none"
          autoCorrect={false} placeholder="rahimhardware.com" editable={isOwner} />
        <Muted>{t.ownDomainHelp} {ip ? <Text style={{ fontWeight: '700', color: colors.text }} selectable>{ip}</Text> : '(server IP)'}</Muted>
        <Muted>{t.ownDomainHelp2}</Muted>
      </Card>

      {isOwner && <Button title={t.save} onPress={save} loading={busy} disabled={!!check && !check.available && check.slug !== site?.slug} />}
    </Screen>
  );
}
