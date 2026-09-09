'use client';

import Link from 'next/link';
import { FileText, Globe, Lock, Users } from 'lucide-react';
import { Badge, Card } from '@/components/ui';
import { Workspace } from '@/lib/api';

/** Summary card for a workspace the signed-in user is a member of. */
export function WorkspaceCard({ workspace }: { workspace: Workspace }) {
  return (
    <Link href={`/workspaces/${workspace.id}`} className="block">
      <Card className="h-full p-5 transition hover:border-primary/40 hover:shadow-md">
        <div className="mb-2 flex items-start justify-between gap-2">
          <h3 className="min-w-0 flex-1 font-serif text-base font-medium leading-snug">
            {workspace.name}
          </h3>
          {workspace.visibility === 'public' ? (
            <Badge tone="info">
              <Globe className="mr-1 h-3 w-3" /> Public
            </Badge>
          ) : (
            <Badge>
              <Lock className="mr-1 h-3 w-3" /> Private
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
            {workspace.member_count} {workspace.member_count === 1 ? 'member' : 'members'}
          </span>
          <span className="inline-flex items-center gap-1">
            <FileText className="h-3.5 w-3.5" />
            {workspace.document_count}{' '}
            {workspace.document_count === 1 ? 'document' : 'documents'}
          </span>
          {workspace.my_role && workspace.my_role !== 'member' && (
            <Badge tone="success">{workspace.my_role}</Badge>
          )}
        </div>
      </Card>
    </Link>
  );
}
