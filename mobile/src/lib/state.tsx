import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import * as SecureStore from 'expo-secure-store';
import { api, type Language, type Session } from './api';

type AppState = {
  ready: boolean;
  session: Session | null;
  language: Language;
  storageError: string | null;
  setLanguage: (value: Language) => void;
};

const Context = createContext<AppState | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [session, setSession] = useState<Session | null>(api.getSession());
  const [language, setLanguageState] = useState<Language>('uz');
  const [storageError, setStorageError] = useState<string | null>(null);

  useEffect(() => {
    const unsubscribe = api.subscribe(setSession);
    let active = true;
    void Promise.allSettled([api.restore(), SecureStore.getItemAsync('ilmai.language')])
      .then(([restored, stored]) => {
        if (!active) return;
        if (restored.status === 'rejected') {
          console.error('Could not restore session', restored.reason);
          setStorageError('Could not read the saved session. Please sign in again.');
        }
        if (stored.status === 'rejected') {
          console.error('Could not read saved language', stored.reason);
          setStorageError('Could not read saved app settings.');
        } else if (stored.value === 'uz' || stored.value === 'en' || stored.value === 'ru') {
          setLanguageState(stored.value);
        }
        setReady(true);
      });
    return () => { active = false; unsubscribe(); };
  }, []);

  const setLanguage = (value: Language) => {
    setLanguageState(value);
    setStorageError(null);
    void SecureStore.setItemAsync('ilmai.language', value).catch((error: unknown) => {
      console.error('Could not save language', error);
      setStorageError('Language change could not be saved.');
    });
  };

  return <Context.Provider value={{ ready, session, language, storageError, setLanguage }}>{children}</Context.Provider>;
}

export function useApp() {
  const value = useContext(Context);
  if (!value) throw new Error('AppProvider is missing');
  return value;
}

const copy = {
  uz: {
    discover: 'Kashf etish', groups: 'Guruhlar', chat: 'Suhbat', library: 'Hujjatlar', profile: 'Profil',
    study: 'O‘qish', login: 'Kirish', register: 'Hisob yaratish', email: 'Email', password: 'Parol', name: 'Ism',
    search: 'Guruhlarni qidirish', searchAction: 'Qidirish', join: 'Qo‘shilish', open: 'Ochish',
    noGroups: 'Hozircha guruhlar yo‘q.', noDocuments: 'Hozircha hujjatlar yo‘q.',
    noMessages: 'Suhbatni boshlang.', noTopics: 'Hozircha mavzular yo‘q.',
    myGroups: 'Mening guruhlarim', joinCode: 'Taklif kodi', createGroup: 'Guruh yaratish',
    groupName: 'Guruh nomi', description: 'Tavsif', subject: 'Yo‘nalish', public: 'Ochiq', private: 'Yopiq',
    topics: 'Mavzular', newTopic: 'Yangi mavzu', reply: 'Javob yozish', send: 'Yuborish',
    upload: 'Hujjat yuklash', ask: 'Savol bering', newChat: 'Yangi suhbat', history: 'Suhbatlar',
    quizzes: 'Testlar', plans: 'Rejalar', gaps: 'Bilim bo‘shliqlari', logout: 'Chiqish',
    loading: 'Yuklanmoqda…', retry: 'Qayta urinish', required: 'Barcha majburiy maydonlarni to‘ldiring.',
    account: 'Ilm AI hisobingiz', slow: 'Server javobi biroz vaqt olishi mumkin.',
    generate: 'Yaratish', start: 'Boshlash', next: 'Keyingi', complete: 'Bajarildi',
    correct: 'To‘g‘ri', incorrect: 'Noto‘g‘ri', selectDocuments: 'Hujjatlarni tanlang',
    sources: 'Manbalar', logoutUnconfirmed: 'Bu qurilmadan chiqdingiz. Serverdagi sessiyani bekor qilish tasdiqlanmadi.',
  },
  en: {
    discover: 'Discover', groups: 'Groups', chat: 'Chat', library: 'Documents', profile: 'Profile',
    study: 'Study', login: 'Sign in', register: 'Create account', email: 'Email', password: 'Password', name: 'Name',
    search: 'Search groups', searchAction: 'Search', join: 'Join', open: 'Open',
    noGroups: 'No groups yet.', noDocuments: 'No documents yet.', noMessages: 'Start a conversation.', noTopics: 'No topics yet.',
    myGroups: 'My groups', joinCode: 'Invite code', createGroup: 'Create group', groupName: 'Group name',
    description: 'Description', subject: 'Subject', public: 'Public', private: 'Private',
    topics: 'Topics', newTopic: 'New topic', reply: 'Write a reply', send: 'Send',
    upload: 'Upload document', ask: 'Ask a question', newChat: 'New chat', history: 'Conversations',
    quizzes: 'Quizzes', plans: 'Plans', gaps: 'Knowledge gaps', logout: 'Sign out',
    loading: 'Loading…', retry: 'Try again', required: 'Complete all required fields.',
    account: 'Your Ilm AI account', slow: 'The server may take a moment to respond.',
    generate: 'Generate', start: 'Start', next: 'Next', complete: 'Mark complete',
    correct: 'Correct', incorrect: 'Incorrect', selectDocuments: 'Select documents',
    sources: 'Sources', logoutUnconfirmed: 'Signed out on this device. Server session revocation could not be confirmed.',
  },
  ru: {
    discover: 'Обзор', groups: 'Группы', chat: 'Чат', library: 'Документы', profile: 'Профиль',
    study: 'Учёба', login: 'Войти', register: 'Создать аккаунт', email: 'Email', password: 'Пароль', name: 'Имя',
    search: 'Поиск групп', searchAction: 'Найти', join: 'Вступить', open: 'Открыть',
    noGroups: 'Пока нет групп.', noDocuments: 'Пока нет документов.', noMessages: 'Начните разговор.', noTopics: 'Пока нет тем.',
    myGroups: 'Мои группы', joinCode: 'Код приглашения', createGroup: 'Создать группу', groupName: 'Название группы',
    description: 'Описание', subject: 'Направление', public: 'Открытая', private: 'Закрытая',
    topics: 'Темы', newTopic: 'Новая тема', reply: 'Написать ответ', send: 'Отправить',
    upload: 'Загрузить документ', ask: 'Задайте вопрос', newChat: 'Новый чат', history: 'Разговоры',
    quizzes: 'Тесты', plans: 'Планы', gaps: 'Пробелы в знаниях', logout: 'Выйти',
    loading: 'Загрузка…', retry: 'Повторить', required: 'Заполните обязательные поля.',
    account: 'Ваш аккаунт Ilm AI', slow: 'Сервер может отвечать не сразу.',
    generate: 'Создать', start: 'Начать', next: 'Далее', complete: 'Завершить',
    correct: 'Верно', incorrect: 'Неверно', selectDocuments: 'Выберите документы',
    sources: 'Источники', logoutUnconfirmed: 'Вы вышли на этом устройстве. Отзыв серверной сессии не подтверждён.',
  },
} as const;

export type CopyKey = keyof typeof copy.uz;
export function useCopy() {
  const { language } = useApp();
  return (key: CopyKey) => copy[language][key];
}
