'use client';

import { FormEvent, useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import {
  ArrowLeft,
  ChevronDown,
  Compass,
  FileText,
  Hash,
  Menu,
  MessageSquare,
  Plus,
  Settings,
  Users,
  X,
} from 'lucide-react';
import { api, User, Workspace, WorkspaceDetail, WorkspacePost } from '@/lib/api';
import { WorkspaceDiscussion } from '@/components/workspace-discussion';
import { WorkspaceResources } from '@/components/workspace-resources';
import { useI18n } from '@/components/i18n-provider';
import './community.css';
import { errorMessage } from '@/lib/utils';

type Section = 'general' | 'documents' | 'members' | 'settings';
const CHANNELS: { id: Section; label: string }[] = [
  { id: 'general', label: 'general' },
];

export default function WorkspaceDetailPage() {
  const params = useParams();
  return (
    <Community
      key={String(params?.workspaceId)}
      workspaceId={Number(params?.workspaceId)}
    />
  );
}

function Community({ workspaceId }: { workspaceId: number }) {
  const router = useRouter();
  const { t } = useI18n();
  const [workspace, setWorkspace] = useState<WorkspaceDetail | null>(null);
  const [communities, setCommunities] = useState<Workspace[]>([]);
  const [user, setUser] = useState<User | null>(null);
  const [section, setSection] = useState<Section>('general');
  const [navigation, setNavigation] = useState(false);
  const [members, setMembers] = useState(true);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [recentDiscussions, setRecentDiscussions] = useState<WorkspacePost[]>([]);
  const [aiThreads, setAiThreads] = useState<WorkspacePost[]>([]);
  const [openPost, setOpenPost] = useState<WorkspacePost | null>(null);
  const [newDiscussion, setNewDiscussion] = useState(false);
  const [discussionName, setDiscussionName] = useState('');
  const [creatingDiscussion, setCreatingDiscussion] = useState(false);
  const activeWorkspaceId = workspace?.id;

  useEffect(() => {
    let active = true;
    setMembers(window.matchMedia('(min-width: 1101px)').matches);
    api.restoreSession().then((authenticated) => {
      if (!authenticated) {
        router.replace('/login');
        return null;
      }
      return Promise.all([
        api.getWorkspace(workspaceId),
        api.listWorkspaces(),
        api.getCurrentUser(),
      ]);
    })
      .then((data) => {
        if (!data) return;
        const [detail, list, me] = data;
        if (active) {
          setWorkspace(detail);
          setCommunities(list);
          setUser(me);
        }
      })
      .catch((err: unknown) => {
        if (active)
          setError(errorMessage(err, t('discussion.failed')));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
    // Translation changes must not refetch the community.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspaceId, router]);

  useEffect(() => {
    if (!navigation) return;
    const close = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setNavigation(false);
    };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [navigation]);

  useEffect(() => {
    if (!activeWorkspaceId) return;
    let active = true;
    const refresh = async () => {
      if (document.hidden) return;
      try {
        const [topics, threads] = await Promise.all([
          api.listWorkspacePosts(workspaceId, undefined, undefined, 'topic'),
          api.listWorkspacePosts(workspaceId, undefined, undefined, 'ai_thread'),
        ]);
        if (active) {
          setRecentDiscussions(topics);
          setAiThreads(threads);
        }
      } catch {
        // Keep the last sidebar state during a transient polling failure.
      }
    };
    void refresh();
    const timer = window.setInterval(refresh, 10000);
    document.addEventListener('visibilitychange', refresh);
    return () => {
      active = false;
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', refresh);
    };
  }, [activeWorkspaceId, workspaceId]);

  const select = (next: Section) => {
    setOpenPost(null);
    setSection(next);
    setNavigation(false);
  };
  const channel = CHANNELS.find((item) => item.id === section);
  if (loading || !workspace)
    return (
      <main className="community-app community-loading">
        <Hash size={40} />
        <h1>{loading ? t('discussion.loading') : error}</h1>
        <Link href="/workspaces">{t('community.back')}</Link>
      </main>
    );

  const startNewDiscussion = () => {
    setError('');
    setNewDiscussion(true);
    setNavigation(false);
  };
  const createDiscussion = async (event: FormEvent) => {
    event.preventDefault();
    const name = discussionName.trim();
    if (!name || creatingDiscussion) return;
    setCreatingDiscussion(true);
    try {
      const post = await api.createWorkspacePost(workspaceId, {
        body: name,
        kind: 'topic',
      });
      setRecentDiscussions((items) => [post, ...items.filter((item) => item.id !== post.id)]);
      setOpenPost(post);
      setSection('general');
      setDiscussionName('');
      setNewDiscussion(false);
      setMembers(false);
      setNavigation(false);
    } catch (err) {
      setError(errorMessage(err, t('discussion.failed')));
    } finally {
      setCreatingDiscussion(false);
    }
  };

  return (
    <main className="community-app">
      <nav className="community-rail" aria-label={t('nav.workspaces')}>
        <Link
          href="/workspaces"
          className="server-icon server-brand"
          title="Ilm AI"
        >
          IL
        </Link>
        <span className="rail-divider" />
        {communities.map((item) => (
          <Link
            key={item.id}
            href={`/workspaces/${item.id}`}
            title={item.name}
            aria-label={item.name}
            aria-current={item.id === workspaceId ? 'page' : undefined}
            className={`server-icon ${item.id === workspaceId ? 'selected' : ''}`}
          >
            {item.name
              .split(/\s+/)
              .filter(Boolean)
              .map((word) => word[0])
              .slice(0, 2)
              .join('')
              .toUpperCase()}
          </Link>
        ))}
        <span className="rail-divider" />
        <Link
          href="/workspaces/discover"
          className="server-icon discover-icon"
          title={t('nav.hub')}
          aria-label={t('nav.hub')}
        >
          <Compass size={24} />
        </Link>
      </nav>
      {navigation && (
        <button
          className="community-scrim"
          aria-label={t('shell.closeMenu')}
          onClick={() => setNavigation(false)}
        />
      )}
      <aside
        className={`community-sidebar ${navigation ? 'is-open' : ''}`}
        aria-label={t('community.navigation')}
      >
        <button className="community-name" onClick={() => select('settings')}>
          <span>{workspace.name}</span>
          <ChevronDown size={18} />
        </button>
        <nav className="channel-navigation">
          <div className="channel-heading">
            <p className="channel-label">{t('community.discussions')}</p>
            <button
              className="new-discussion"
              onClick={startNewDiscussion}
              title={t('community.newDiscussion')}
              aria-label={t('community.newDiscussion')}
            >
              <Plus size={19} />
              <span>{t('community.newDiscussion')}</span>
            </button>
          </div>
          <button
            onClick={() => select('general')}
            aria-current={section === 'general' && !openPost ? 'page' : undefined}
            className={`channel-link ${section === 'general' && !openPost ? 'selected' : ''}`}
          >
            <Hash size={21} />
            <span>{t('community.allMessages')}</span>
          </button>
          {recentDiscussions.map((post) => (
            <button
              key={post.id}
              onClick={() => {
                setSection('general');
                setOpenPost(post);
                setMembers(false);
                setNavigation(false);
              }}
              aria-current={openPost?.id === post.id ? 'page' : undefined}
              className={`channel-link discussion-link ${openPost?.id === post.id ? 'selected' : ''}`}
            >
              <Hash size={21} />
              <span>{post.body.split(/\r?\n/)[0].slice(0, 32) || t('community.untitledDiscussion')}</span>
            </button>
          ))}
          {recentDiscussions.length === 0 && (
            <p className="channel-empty">{t('community.noTopics')}</p>
          )}
          {aiThreads.length > 0 && <>
            <div className="channel-divider" />
            <p className="channel-label">{t('community.aiThreads')}</p>
            {aiThreads.map((post) => (
              <button
                key={post.id}
                onClick={() => {
                  setSection('general');
                  setOpenPost(post);
                  setMembers(false);
                  setNavigation(false);
                }}
                aria-current={openPost?.id === post.id ? 'page' : undefined}
                className={`channel-link discussion-link ${openPost?.id === post.id ? 'selected' : ''}`}
              >
                <MessageSquare size={19} />
                <span>{post.body.replace(/#ilmai\b\s*/i, '').split(/\r?\n/)[0].slice(0, 32) || t('community.aiThreads')}</span>
              </button>
            ))}
          </>}
          <div className="channel-divider" />
          <p className="channel-label">{t('community.resources')}</p>
          {(
            [
              { id: 'documents', icon: FileText },
              { id: 'members', icon: Users },
              { id: 'settings', icon: Settings },
            ] as const
          ).map(({ id, icon: Icon }) => (
            <button
              key={id}
              onClick={() => select(id)}
              className={`channel-link ${section === id ? 'selected' : ''}`}
              aria-current={section === id ? 'page' : undefined}
            >
              <Icon size={19} />
              <span>{t(`community.${id}`)}</span>
            </button>
          ))}
        </nav>
        <footer className="community-account">
          <div className="member-row">
            <span className="chat-avatar">{(user?.full_name || 'S')[0]}</span>
            <span>{user?.full_name || t('shell.learner')}</span>
          </div>
          <Link href="/dashboard">
            <ArrowLeft size={18} />
            {t('community.back')}
          </Link>
        </footer>
      </aside>
      <section
        className="community-main"
        aria-label={
          channel ? t(`community.${channel.label}`) : t(`community.${section}`)
        }
      >
        <header className="community-header">
          <button
            className="chat-icon mobile-menu"
            onClick={() => setNavigation(!navigation)}
            aria-label={t('shell.openMenu')}
            aria-expanded={navigation}
          >
            <Menu size={21} />
          </button>
          {openPost?.kind === 'ai_thread' ? (
            <MessageSquare className="channel-hash" size={23} />
          ) : channel ? (
            <Hash className="channel-hash" size={25} />
          ) : (
            <FileText size={23} />
          )}
          <h1>
            {openPost
              ? openPost.body.split(/\r?\n/)[0]
              : channel
              ? t(`community.${channel.label}`)
              : t(`community.${section}`)}
          </h1>
          <span className="channel-topic">
            {openPost?.kind === 'ai_thread'
              ? recentDiscussions.find((item) => item.id === openPost.parent_id)?.body || workspace.name
              : workspace.subject || workspace.name}
          </span>
          <button
            className={`chat-icon member-toggle ${members ? 'active' : ''}`}
            onClick={() => setMembers(!members)}
            aria-label={t('community.members')}
            aria-pressed={members}
          >
            <Users size={22} />
          </button>
        </header>
        <div className="community-body">
          {channel ? (
            <WorkspaceDiscussion
              openPost={openPost}
              onSelectPost={(post) => {
                setOpenPost(post);
                setMembers(false);
              }}
              onAiThread={(post) => setAiThreads((items) => [post, ...items.filter((item) => item.id !== post.id)])}
              onNewDiscussion={startNewDiscussion}
              key={section}
              workspaceId={workspaceId}
              channel={t(`community.${channel.label}`)}
            />
          ) : (
            <div className="resource-scroll">
              <WorkspaceResources
                key={section}
                onChange={setWorkspace}
                workspaceId={workspaceId}
                section={section as 'documents' | 'members' | 'settings'}
              />
            </div>
          )}
          {members && (
            <aside
              className="community-members"
              aria-label={t('community.members')}
            >
              <div className="member-heading">
                <p className="channel-label">
                  {t('community.members')} — {workspace.members.length}
                </p>
                <button
                  className="chat-icon"
                  onClick={() => setMembers(false)}
                  aria-label={t('community.close')}
                >
                  <X size={16} />
                </button>
              </div>
              {workspace.members.map((member) => (
                <div className="member-row" key={member.user_id}>
                  <span className="chat-avatar">
                    {(member.full_name || member.email || '?')[0].toUpperCase()}
                  </span>
                  <div>
                    <strong>
                      {member.full_name || member.email || t('shell.learner')}
                    </strong>
                    <small>{member.role}</small>
                  </div>
                </div>
              ))}
              <div className="member-bot">
                <div className="member-row">
                  <span className="chat-avatar bot-avatar">IL</span>
                  <div>
                    <strong>
                      Ilm AI <span className="bot-tag">APP</span>
                    </strong>
                    <small>{t('community.botHint')}</small>
                  </div>
                </div>
              </div>
            </aside>
          )}
        </div>
      </section>
      {newDiscussion && (
        <div className="discussion-modal" role="presentation" onMouseDown={() => setNewDiscussion(false)}>
          <form
            className="discussion-modal-card"
            onSubmit={createDiscussion}
            onMouseDown={(event) => event.stopPropagation()}
          >
            <div>
              <h2>{t('community.newDiscussion')}</h2>
              <p>{t('community.newDiscussionHint')}</p>
            </div>
            <label>
              <span>{t('community.discussionName')}</span>
              <input
                autoFocus
                value={discussionName}
                onChange={(event) => setDiscussionName(event.target.value)}
                maxLength={120}
                placeholder={t('community.discussionNamePlaceholder')}
                required
              />
            </label>
            {error && <p className="chat-error" role="alert">{error}</p>}
            <div className="discussion-modal-actions">
              <button type="button" onClick={() => setNewDiscussion(false)}>
                {t('action.cancel')}
              </button>
              <button type="submit" disabled={!discussionName.trim() || creatingDiscussion}>
                {creatingDiscussion ? t('discussion.saving') : t('community.createDiscussion')}
              </button>
            </div>
          </form>
        </div>
      )}
    </main>
  );
}
