import { type ReactNode } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View, type TextInputProps } from 'react-native';

export const colors = { ink: '#172044', muted: '#67718C', purple: '#5945D9', pale: '#F4F5FB', border: '#E5E7F0', white: '#FFFFFF', danger: '#BE3340' };

export function Page({ children }: { children: ReactNode }) {
  return <ScrollView style={styles.page} contentContainerStyle={styles.pageContent} keyboardShouldPersistTaps="handled">{children}</ScrollView>;
}

export function Card({ children }: { children: ReactNode }) {
  return <View style={styles.card}>{children}</View>;
}

export function Title({ children }: { children: ReactNode }) {
  return <Text style={styles.title}>{children}</Text>;
}

export function Body({ children }: { children: ReactNode }) {
  return <Text style={styles.body}>{children}</Text>;
}

export function ErrorText({ message }: { message: string | null }) {
  return message ? <Text accessibilityRole="alert" style={styles.error}>{message}</Text> : null;
}

export function Field({ label, ...props }: TextInputProps & { label: string }) {
  return <View style={styles.field}><Text style={styles.label}>{label}</Text><TextInput accessibilityLabel={label} placeholderTextColor="#8D95A9" style={styles.input} {...props} /></View>;
}

export function Button({ title, onPress, disabled, secondary }: { title: string; onPress: () => void; disabled?: boolean; secondary?: boolean }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={title} disabled={disabled} onPress={onPress} style={({ pressed }) => [styles.button, secondary && styles.secondaryButton, disabled && styles.disabled, pressed && styles.pressed]}>
    <Text style={[styles.buttonText, secondary && styles.secondaryText]}>{title}</Text>
  </Pressable>;
}

export function Busy({ label = 'Loading…' }: { label?: string }) {
  return <View style={styles.busy}><ActivityIndicator color={colors.purple} /><Text style={styles.body}>{label}</Text></View>;
}

export const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.pale },
  pageContent: { padding: 18, paddingBottom: 36, gap: 14 },
  card: { padding: 17, gap: 9, backgroundColor: colors.white, borderWidth: 1, borderColor: colors.border, borderRadius: 18 },
  title: { fontSize: 26, fontWeight: '800', color: colors.ink, letterSpacing: -0.7 },
  body: { fontSize: 15, lineHeight: 22, color: colors.muted },
  label: { color: colors.ink, fontSize: 14, fontWeight: '600', marginBottom: 7 },
  field: { gap: 0 },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: 12, paddingHorizontal: 14, color: colors.ink, backgroundColor: colors.white, fontSize: 16 },
  button: { minHeight: 48, justifyContent: 'center', alignItems: 'center', paddingHorizontal: 16, borderRadius: 12, backgroundColor: colors.purple },
  buttonText: { color: colors.white, fontSize: 15, fontWeight: '700' },
  secondaryButton: { backgroundColor: '#EDEAFE' },
  secondaryText: { color: colors.purple },
  disabled: { opacity: 0.55 },
  pressed: { opacity: 0.8 },
  error: { color: colors.danger, fontSize: 14, lineHeight: 20 },
  busy: { padding: 30, gap: 10, alignItems: 'center' },
});
