import Ionicons from '@expo/vector-icons/Ionicons';
import { Tabs } from 'expo-router';
import { ComponentProps } from 'react';
import { ColorValue } from 'react-native';

import { useI18n } from '../../src/i18n';
import { colors } from '../../src/ui';

type Icon = ComponentProps<typeof Ionicons>['name'];

export default function TabsLayout() {
  const { t } = useI18n();
  const tab = (title: string, icon: Icon) => ({
    title,
    tabBarIcon: ({ color, size }: { color: ColorValue; size: number }) => <Ionicons name={icon} color={color as string} size={size} />,
  });
  return (
    <Tabs
      screenOptions={{
        headerStyle: { backgroundColor: colors.primary },
        headerTintColor: '#fff',
        tabBarActiveTintColor: colors.primary,
        tabBarLabelStyle: { fontSize: 12 },
      }}
    >
      <Tabs.Screen name="index" options={tab(t.dashboard, 'home')} />
      <Tabs.Screen name="sell" options={tab(t.sell, 'cart')} />
      <Tabs.Screen name="products" options={tab(t.products, 'cube')} />
      <Tabs.Screen name="customers" options={tab(t.customers, 'people')} />
      <Tabs.Screen name="more" options={tab(t.more, 'menu')} />
    </Tabs>
  );
}
