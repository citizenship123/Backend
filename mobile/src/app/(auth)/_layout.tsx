import { Redirect, Stack } from 'expo-router';
import { Busy } from '@/components/ui';
import { useApp } from '@/lib/state';

export default function AuthLayout() {
  const { ready, session } = useApp();
  if (!ready) return <Busy />;
  if (session) return <Redirect href="/discover" />;
  return <Stack screenOptions={{ headerShown: false }} />;
}
