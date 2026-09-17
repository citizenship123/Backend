'use client';

import Link from 'next/link';
import { FileText, Globe, Lock, Users } from 'lucide-react';
import { Badge, Card } from '@/components/ui';
import { useI18n } from '@/components/i18n-provider';
import { Workspace } from '@/lib/api';

/** Summary card for a workspace the signed-in user is a member of. */
export function WorkspaceCard({ workspace }: { workspace: Workspace }) {
  const { t } = useI18n();

  return (
    <Link href={`/workspaces/${workspace.id}`} className="group block h-full">
      <Card className="h-full p-5 transition-all group-hover:-translate-y-1 group-hover:border-primary/30 group-hover:shadow-md">
        <div className="mb-2 flex items-start justify-between gap-2">
          <h3 className="min-w-0 flex-1 text-base font-semibold leading-snug transition-colors group-hover:text-primary">
            {workspace.name}
          </h3>
          {workspace.visibility === 'public' ? (
            <Badge tone="info">
              <Globe className="mr-1 h-3 w-3" /> {t('ws.visibility.public')}
            </Badge>
          ) : (
            <Badge>
              <Lock className="mr-1 h-3 w-3" /> {t('ws.visibility.private')}
            </Badge>
          )}
        </div>

        {workspace.subject && (
          <p className="mb-2 text-xs font-medium uppercase tracking-wide text-primary">
            {workspace.subject}
          </p>
        )}

        {workspace.description && (
          <p className="mb-3 line-clamp-2 text-sm text-muted-foreground">
            {workspace.description}
          </p>
        )}

        <div className="mt-auto flex items-center gap-4 pt-2 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <Users className="h-3.5 w-3.5" />
            {t('ws.members', { count: workspace.member_count })}
          </span>
          <span className="inline-flex items-center gap-1">
            <FileText className="h-3.5 w-3.5" />
            {t('ws.documents', { count: workspace.document_count })}
          </span>
          {workspace.my_role && workspace.my_role !== 'member' && (
            <Badge tone="success">{t(`ws.role.${workspace.my_role}`)}</Badge>
          )}
        </div>
      </Card>
    </Link>
  );
}
