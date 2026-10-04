import { Redirect, Tabs } from 'expo-router';
import { Text } from 'react-native';
import { Busy, colors } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

export default function TabLayout() {
  const { ready, session } = useApp();
  const t = useCopy();
  if (!ready) return <Busy />;
  if (!session) return <Redirect href="/login" />;
  const tabs = [
    ['discover', 'discover', '⌕'], ['groups', 'groups', '♧'], ['chat', 'chat', '✦'],
    ['library', 'library', '▤'], ['profile', 'profile', '◉'],
  ] as const;
  return <Tabs screenOptions={{ tabBarActiveTintColor: colors.purple, tabBarInactiveTintColor: colors.muted, tabBarStyle: { height: 64, paddingBottom: 6 }, headerStyle: { backgroundColor: colors.white }, headerTintColor: colors.ink }}>
    {tabs.map(([name, key, icon]) => <Tabs.Screen key={name} name={name} options={{ title: t(key), tabBarIcon: ({ color }) => <Text style={{ color, fontSize: 23 }}>{icon}</Text> }} />)}
  </Tabs>;
}
