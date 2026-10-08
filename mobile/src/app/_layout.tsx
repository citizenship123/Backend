import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { AppProvider } from '@/lib/state';
import { colors } from '@/components/ui';

export default function RootLayout() {
  return <AppProvider>
    <StatusBar style="dark" />
    <Stack screenOptions={{ headerStyle: { backgroundColor: colors.white }, headerTintColor: colors.ink, contentStyle: { backgroundColor: colors.pale } }}>
      <Stack.Screen name="index" options={{ headerShown: false }} />
      <Stack.Screen name="(auth)" options={{ headerShown: false }} />
      <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
      <Stack.Screen name="group/[id]" options={{ title: 'Ilm AI' }} />
      <Stack.Screen name="topic/[groupId]/[id]" options={{ title: 'Discussion' }} />
      <Stack.Screen name="group/new" options={{ title: 'New group' }} />
      <Stack.Screen name="group/ai/[id]" options={{ title: 'Ilm AI' }} />
      <Stack.Screen name="study" options={{ title: 'Study' }} />
      <Stack.Screen name="quiz/[id]" options={{ title: 'Quiz' }} />
      <Stack.Screen name="quiz/new" options={{ title: 'New quiz' }} />
      <Stack.Screen name="plan/[id]" options={{ title: 'Plan' }} />
      <Stack.Screen name="plan/new" options={{ title: 'New plan' }} />
    </Stack>
  </AppProvider>;
}
