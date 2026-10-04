import { Pressable, Text, View } from 'react-native';
import { type Workspace } from '@/lib/api';
import { Card, colors } from './ui';

export function GroupCard({ group, onPress, action }: { group: Workspace; onPress: () => void; action: string }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={`${action}: ${group.name}`} onPress={onPress}>
    <Card>
      <Text style={{ color: colors.ink, fontSize: 18, fontWeight: '700' }}>{group.name}</Text>
      {group.subject ? <Text style={{ color: colors.purple, fontWeight: '600' }}>{group.subject}</Text> : null}
      {group.description ? <Text style={{ color: colors.muted, lineHeight: 21 }} numberOfLines={3}>{group.description}</Text> : null}
      <View style={{ flexDirection: 'row', gap: 16, marginTop: 3 }}>
        <Text style={{ color: colors.muted }}>◉ {group.member_count}</Text>
        <Text style={{ color: colors.muted }}>▤ {group.document_count}</Text>
        <Text style={{ color: colors.muted }}>{group.visibility === 'public' ? '🌐' : '🔒'}</Text>
      </View>
      <Text style={{ color: colors.purple, fontWeight: '700', marginTop: 4 }}>{action} →</Text>
    </Card>
  </Pressable>;
}
