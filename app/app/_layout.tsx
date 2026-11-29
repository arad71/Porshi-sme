import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { ActivityIndicator, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { AuthProvider, useAuth } from '../src/auth';
import { I18nProvider, useI18n } from '../src/i18n';
import { SyncProvider } from '../src/offline';
import { loadPublicConfig } from '../src/public-config';

loadPublicConfig(); // main domain / shop branding, needed by links before and after login
import { colors } from '../src/ui';

function RootStack() {
  const { user, ready } = useAuth();
  const { t } = useI18n();
  if (!ready) {
    return (
      <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
        <ActivityIndicator size="large" color={colors.primary} />
      </View>
    );
  }
  const mustChange = !!user?.must_change_password;
  return (
    <Stack screenOptions={{ headerStyle: { backgroundColor: colors.primary }, headerTintColor: '#fff' }}>
      <Stack.Protected guard={!!user && mustChange}>
        <Stack.Screen name="first-password" options={{ title: t.firstPasswordTitle, headerBackVisible: false }} />
      </Stack.Protected>
      <Stack.Protected guard={!!user && !mustChange}>
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="product-form" options={{ title: t.newProduct, presentation: 'modal' }} />
        <Stack.Screen name="party-form" options={{ title: t.add, presentation: 'modal' }} />
        <Stack.Screen name="customer/[id]" options={{ title: t.customer }} />
        <Stack.Screen name="supplier/[id]" options={{ title: t.supplier }} />
        <Stack.Screen name="sale/[id]" options={{ title: t.invoice }} />
        <Stack.Screen name="sales" options={{ title: t.salesHistory }} />
        <Stack.Screen name="suppliers" options={{ title: t.suppliers }} />
        <Stack.Screen name="purchase" options={{ title: t.newPurchase }} />
        <Stack.Screen name="expenses" options={{ title: t.expenses }} />
        <Stack.Screen name="sync" options={{ title: t.offlineQueue }} />
        <Stack.Screen name="shops" options={{ title: t.myShops }} />
        <Stack.Screen name="staff" options={{ title: t.staff }} />
        <Stack.Screen name="website" options={{ title: t.myWebsite }} />
        <Stack.Screen name="orders" options={{ title: t.onlineOrders }} />
        <Stack.Screen name="order/[id]" options={{ title: t.orderNo }} />
        <Stack.Screen name="password" options={{ title: t.changePassword }} />
        <Stack.Screen name="activity" options={{ title: t.activity }} />
        <Stack.Screen name="delete-shop" options={{ title: t.deleteShop }} />
      </Stack.Protected>
      <Stack.Protected guard={!user}>
        <Stack.Screen name="login" options={{ headerShown: false }} />
        <Stack.Screen name="register" options={{ title: t.register }} />
        <Stack.Screen name="forgot" options={{ title: t.forgot }} />
      </Stack.Protected>
    </Stack>
  );
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <I18nProvider>
        <AuthProvider>
          <SyncProvider>
            <StatusBar style="light" />
            <RootStack />
          </SyncProvider>
        </AuthProvider>
      </I18nProvider>
    </SafeAreaProvider>
  );
}
