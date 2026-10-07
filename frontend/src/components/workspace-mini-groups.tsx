'use client';

import { useState } from 'react';
import { ChevronRight, Plus, Trash2, Users } from 'lucide-react';
import { api, WorkspacePost } from '@/lib/api';
import { useI18n } from '@/components/i18n-provider';
import { errorMessage } from '@/lib/utils';

/**
 * The group's mini-groups, as a list to pick from.
 *
 * Mini-groups are created by the owner and admins only, so the create button
 * is offered only when `onCreate` is given; the server enforces the same rule.
 */
export function MiniGroupList({
  workspaceId,
  miniGroups,
  onOpen,
  onCreate,
  onDeleted,
}: {
  workspaceId: number;
  miniGroups: WorkspacePost[];
  onOpen: (miniGroup: WorkspacePost) => void;
  onCreate?: () => void;
  onDeleted: (miniGroupId: number) => void;
}) {
  const { t, formatDate } = useI18n();
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [error, setError] = useState('');

  const remove = async (miniGroup: WorkspacePost) => {
    if (!window.confirm(t('discussion.deleteConfirm'))) return;
    setDeletingId(miniGroup.id);
    setError('');
    try {
      await api.deleteWorkspacePost(workspaceId, miniGroup.id);
      onDeleted(miniGroup.id);
    } catch (err) {
      setError(errorMessage(err, t('discussion.failed')));
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="mini-group-page">
      <div className="channel-welcome">
        <span className="welcome-hash">
          <Users size={34} />
        </span>
        <h2>{t('community.allMessages')}</h2>
        <p>{t(miniGroups.length ? 'community.chooseDiscussion' : 'community.noTopics')}</p>
        {onCreate ? (
          <button className="welcome-action" onClick={onCreate}>
            <Plus size={18} />
            {t('community.newDiscussion')}
          </button>
        ) : (
          <p className="welcome-note">{t('community.adminsCreate')}</p>
        )}
      </div>

      {error && (
        <p role="alert" className="chat-error">
          {error}
        </p>
      )}

      <ul className="mini-group-list">
        {miniGroups.map((miniGroup) => (
          <li key={miniGroup.id} className="mini-group-card">
            <button className="mini-group-open" onClick={() => onOpen(miniGroup)}>
              <span className="mini-group-name">
                {miniGroup.body.split(/\r?\n/)[0] || t('community.untitledDiscussion')}
              </span>
              <span className="mini-group-meta">
                {miniGroup.author_name} · {formatDate(miniGroup.created_at)}
              </span>
              <ChevronRight size={18} aria-hidden="true" />
            </button>
            {miniGroup.can_manage && (
              <button
                className="mini-group-delete"
                disabled={deletingId === miniGroup.id}
                title={t('discussion.delete')}
                aria-label={`${t('discussion.delete')}: ${miniGroup.body}`}
                onClick={() => void remove(miniGroup)}
              >
                <Trash2 size={15} />
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
