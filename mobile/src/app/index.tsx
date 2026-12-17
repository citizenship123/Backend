import { Redirect } from 'expo-router';
import { Busy } from '@/components/ui';
import { useApp } from '@/lib/state';

export default function Index() {
  const { ready, session } = useApp();
  if (!ready) return <Busy />;
  return <Redirect href={session ? '/discover' : '/login'} />;
}
