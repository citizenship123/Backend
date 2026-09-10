/**
 * Interface translations for English, Uzbek and Russian.
 *
 * Deliberately dependency-free: a flat dictionary, a tiny lookup, and the
 * browser's own Intl.PluralRules. A translation library would add more to the
 * bundle than the dictionaries themselves, and this app ships to people on slow
 * connections and cheap phones.
 *
 * Plural forms matter here — Russian selects between one/few/many ("1 участник",
 * "2 участника", "5 участников"), and getting it wrong reads as broken. Uzbek
 * does not inflate the noun after a numeral at all. Intl.PluralRules knows all
 * of this, so entries that vary by count are objects keyed by CLDR category.
 */

export const LANGUAGES = {
  en: 'English',
  uz: "O'zbekcha",
  ru: 'Русский',
} as const;

export type Language = keyof typeof LANGUAGES;

export const DEFAULT_LANGUAGE: Language = 'en';

export const LANGUAGE_STORAGE_KEY = 'ilm-ai-language';

export function isLanguage(value: unknown): value is Language {
  return typeof value === 'string' && value in LANGUAGES;
}

/** A plural entry is keyed by CLDR category; `other` is always required. */
type PluralForms = { other: string } & Partial<
  Record<'zero' | 'one' | 'two' | 'few' | 'many', string>
>;

type Entry = string | PluralForms;
type Dictionary = Record<string, Entry>;

export type TranslateVars = Record<string, string | number>;

const en: Dictionary = {
  "discover.pagination": "Group pages",
  "discover.previous": "Previous",
  "discover.next": "Next",
  "discover.page": "Page {count}",

  "discussion.title": "Discussion",
  "discussion.intro": "Ask for help, find project partners, or share progress. Only workspace members can read these posts. Share explanations and credit your sources.",
  "community.back": "Back to dashboard",
  "community.navigation": "Community navigation",
  "community.discussions": "Discussions",
  "community.general": "general",
  "community.questions": "questions",
  "community.projects": "projects",
  "community.updates": "updates",
  "community.resources": "Resources",
  "community.documents": "Shared documents",
  "community.members": "Members",
  "community.settings": "Community settings",
  "community.close": "Close",
  "community.botHint": "Mention #ilmai to ask",
  "community.thread": "Thread",
  "community.threadHint": "Replies to this message",
  "community.channelHint": "Messages refresh automatically",
  "community.openThread": "Open thread",
  "community.welcome": "Welcome to #{channel}",
  "community.welcomeHint": "Start a conversation with your teammates.",
  "community.message": "Message #{channel}",
  "community.composerHint": "#ilmai asks Ilm AI",
  "community.keyboardHint": "· Enter to send · Shift+Enter for a new line",
  "community.aiPrivacy": "What does Ilm AI see?",
  "discussion.aiHint": "Mention #ilmai in a post or reply to ask Ilm AI. This thread will be sent to our AI provider.",
  "discussion.aiThinking": "Ilm AI is replying…",
  "discussion.aiLabel": "AI-generated · Check important details",
  "discussion.aiFailed": "Ilm AI could not respond. Your message was saved. Try #ilmai again in a reply shortly.",
  "discussion.type": "Post type",
  "discussion.question": "Question",
  "discussion.project": "Find collaborators",
  "discussion.update": "Update",
  "discussion.prompt": "What are you working on?",
  "discussion.replyPrompt": "Write a helpful reply",
  "discussion.saving": "Saving…",
  "discussion.post": "Post to workspace",
  "discussion.reply": "Send reply",
  "discussion.failed": "Could not save. Please try again.",
  "discussion.loading": "Loading discussions…",
  "discussion.empty": "Start a conversation. Tell the group what you are studying and where you need help.",
  "discussion.noReplies": "No replies yet. Be the first to help.",
  "discussion.resolved": "Resolved",
  "discussion.hideReplies": "Hide replies",
  "discussion.replies": "Read / add replies",
  "discussion.reopen": "Reopen question",
  "discussion.resolve": "Mark resolved",
  "discussion.deleteConfirm": "Delete this post and its replies? This cannot be undone.",
  "discussion.delete": "Delete",
  "discussion.refresh": "Refresh",
  "discussion.older": "Older posts",
  "nav.hub": "Community hub",

  // Navigation and shell
  'nav.dashboard': 'Dashboard',
  'nav.companion': 'AI Companion',
  'nav.workspaces': 'Workspaces',
  'nav.study': 'Study',
  'nav.documents': 'Documents',
  'nav.quizzes': 'Quizzes',
  'nav.learningPlan': 'Learning Plan',
  'nav.gaps': 'Gaps Report',
  'nav.account': 'Account',
  'nav.profile': 'Profile',
  'nav.telegram': 'Telegram',
  'nav.mobile.home': 'Home',
  'nav.mobile.chat': 'Chat',
  'nav.mobile.docs': 'Docs',
  'nav.mobile.quiz': 'Quiz',
  'nav.mobile.groups': 'Groups',
  'shell.learner': 'Learner',
  'shell.logout': 'Log out',
  'shell.openMenu': 'Open menu',
  'shell.closeMenu': 'Close menu',
  'shell.language': 'Language',
  'shell.toggleTheme': 'Toggle theme',

  // Shared actions
  'action.cancel': 'Cancel',
  'action.save': 'Save',
  'action.delete': 'Delete',
  'action.join': 'Join',
  'action.joining': 'Joining…',
  'action.copy': 'Copy',
  'action.copied': 'Copied',
  'action.search': 'Search',
  'action.upload': 'Upload',
  'action.back': 'Back',

  // Workspaces
  'ws.title': 'Workspaces',
  'ws.intro':
    'A workspace is where a course, a lab, or a study group keeps its material together. Share a document into one and everyone in it can chat with the AI about it, quiz themselves on it, and build learning plans from it.',
  'ws.discover': 'Discover',
  'ws.new': 'New workspace',
  'ws.create.heading': 'Start a workspace',
  'ws.create.name': 'Name',
  'ws.create.namePlaceholder': 'Organic Chemistry 201',
  'ws.create.subject': 'Field of study',
  'ws.create.subjectPlaceholder': 'Chemistry',
  'ws.create.optional': '(optional)',
  'ws.create.purpose': 'What is it for?',
  'ws.create.purposePlaceholder':
    'Second-year reaction mechanisms — notes, past papers, and problem sets.',
  'ws.create.whoCanFind': 'Who can find it',
  'ws.create.submit': 'Create workspace',
  'ws.create.submitting': 'Creating…',
  'ws.create.failed': 'Could not create the workspace.',
  'ws.visibility.private': 'Private',
  'ws.visibility.privateHint': 'Only people you give the join code to.',
  'ws.visibility.public': 'Public',
  'ws.visibility.publicHint': 'Listed in Discover so anyone can join.',
  'ws.join.heading': 'Join with a code',
  'ws.join.hint': 'Someone shared an eight-character code with you? Enter it here.',
  'ws.join.label': 'Join code',
  'ws.join.failed': 'Could not join with that code.',
  'ws.empty.title': 'You are not in any workspace yet',
  'ws.empty.description':
    'Create one for your course or research group, join with a code, or browse the public ones.',
  'ws.loadFailed': 'Could not load your workspaces.',
  'ws.members': { one: '{count} member', other: '{count} members' },
  'ws.documents': { one: '{count} document', other: '{count} documents' },
  'ws.role.owner': 'owner',
  'ws.role.admin': 'admin',
  'ws.role.member': 'member',

  // Discover
  'discover.title': 'Discover',
  'discover.intro':
    'Public workspaces other students and researchers have opened up. Join one to read what they have shared and study alongside them.',
  'discover.myWorkspaces': 'My workspaces',
  'discover.searchPlaceholder': 'Search by name or description',
  'discover.searchLabel': 'Search workspaces',
  'discover.allFields': 'All fields',
  'discover.empty.title': 'Nothing public here yet',
  'discover.empty.noMatch': 'No public workspace matches that. Try a different search.',
  'discover.empty.beFirst':
    'Be the first — create a workspace and set it to public so others can find it.',
  'discover.empty.action': 'Create a workspace',
  'discover.loadFailed': 'Could not load public workspaces.',
  'discover.joinFailed': 'Could not join that workspace.',
  'discover.shared': '{count} shared',

  // Workspace detail
  'wsd.allWorkspaces': 'All workspaces',
  'wsd.notFound': 'Workspace not found',
  'wsd.notFoundHint': 'It may have been deleted, or you are no longer a member.',
  'wsd.backToWorkspaces': 'Back to workspaces',
  'wsd.loadFailed': 'Could not load this workspace.',
  'wsd.actionFailed': 'That did not work.',
  'wsd.askAI': 'Ask the AI',
  'wsd.quizMe': 'Quiz me',
  'wsd.inLibraryNote':
    'Everything shared here is already part of your library — the AI companion, quizzes, and learning plans can all use it.',
  'wsd.invite.heading': 'Invite people',
  'wsd.invite.hint': 'Share this code. Anyone with it can join — no email needed.',
  'wsd.invite.newCode': 'New code',
  'wsd.invite.rotateHint': 'Generating a new code stops the old one from working.',
  'wsd.material.heading': 'Shared material ({count})',
  'wsd.material.share': 'Share a document',
  'wsd.material.pick': 'Pick one of your documents',
  'wsd.material.nothingLeft': 'Nothing left to share.',
  'wsd.material.uploadFirst': 'Upload a document',
  'wsd.material.first': 'first.',
  'wsd.material.empty':
    'Nothing shared yet. Add the first document and everyone here can start studying from it.',
  'wsd.material.sharedByYou': 'Shared by you',
  'wsd.material.sharedBy': 'Shared by {name}',
  'wsd.material.someone': 'a member',
  'wsd.material.remove': 'Remove from workspace',
  'wsd.members.heading': 'Members ({count})',
  'wsd.members.joined': 'Joined {date}',
  'wsd.members.makeAdmin': 'Make admin',
  'wsd.members.makeMember': 'Make member',
  'wsd.members.remove': 'Remove from workspace',
  'wsd.danger.delete': 'Delete this workspace',
  'wsd.danger.leave': 'Leave this workspace',
  'wsd.danger.deleteHint':
    'Members lose access to the shared material. Nobody loses their own uploads — shared documents simply go back to being private.',
  'wsd.danger.leaveHint':
    'You lose access to what others shared here. Anything you shared comes back to you.',
  'wsd.danger.deleteButton': 'Delete workspace',
  'wsd.danger.leaveButton': 'Leave workspace',
  'wsd.danger.confirmDelete': 'Delete "{name}"? This cannot be undone.',
  'wsd.danger.confirmLeave': 'Leave "{name}"?',

  // Documents
  'docs.title': 'Documents',
  'docs.all': 'All',
  'docs.uncategorized': 'Uncategorized',
  'docs.sharedWithYou': 'Shared with you',
  'docs.addToCollection': 'Add to collection',
  'docs.changeCollection': 'Change collection',
  'docs.collectionPlaceholder': 'Collection name',
  'docs.shareWith': 'Share with…',
  'docs.shareWithWorkspace': 'Share with a workspace',
  'docs.stopSharing': 'Stop sharing with {name}',
  'docs.stopSharingGeneric': 'the workspace',
  'docs.deleteQ': 'Delete?',
  'docs.yes': 'Yes',
  'docs.no': 'No',
  'docs.openOriginal': 'Open the original file',
  'docs.chunks': { one: '{count} chunk', other: '{count} chunks' },
  'docs.loadFailed': 'Failed to load documents',
  'docs.updateFailed': 'Failed to update document',
  'docs.shareFailed': 'Failed to share document',
  'docs.unshareFailed': 'Failed to stop sharing',
};

const uz: Dictionary = {
  "discover.pagination": "Guruh sahifalari",
  "discover.previous": "Oldingi",
  "discover.next": "Keyingi",
  "discover.page": "{count}-sahifa",

  "discussion.title": "Muhokama",
  "discussion.intro": "Yordam so‘rang, loyiha uchun hamkor toping yoki natijalarni ulashing. Yozuvlarni faqat guruh a’zolari ko‘radi. Tushuntirish bering va manbalarni ko‘rsating.",
  "community.back": "Bosh sahifaga qaytish",
  "community.navigation": "Hamjamiyat menyusi",
  "community.discussions": "Muhokamalar",
  "community.general": "umumiy",
  "community.questions": "savollar",
  "community.projects": "loyihalar",
  "community.updates": "yangiliklar",
  "community.resources": "Resurslar",
  "community.documents": "Umumiy hujjatlar",
  "community.members": "A’zolar",
  "community.settings": "Hamjamiyat sozlamalari",
  "community.close": "Yopish",
  "community.botHint": "#ilmai yozib so‘rang",
  "community.thread": "Javoblar",
  "community.threadHint": "Ushbu xabarga javoblar",
  "community.channelHint": "Xabarlar avtomatik yangilanadi",
  "community.openThread": "Javoblarni ochish",
  "community.welcome": "#{channel} kanaliga xush kelibsiz",
  "community.welcomeHint": "Jamoadoshlaringiz bilan suhbat boshlang.",
  "community.message": "#{channel} uchun xabar",
  "community.composerHint": "#ilmai — Ilm AI’dan so‘rash",
  "community.keyboardHint": "· Enter — yuborish · Shift+Enter — yangi qator",
  "community.aiPrivacy": "Ilm AI nimani ko‘radi?",
  "discussion.aiHint": "Ilm AI’dan so‘rash uchun yozuv yoki javobda #ilmai yozing. Ushbu suhbat AI provayderimizga yuboriladi.",
  "discussion.aiThinking": "Ilm AI javob yozmoqda…",
  "discussion.aiLabel": "AI javobi · Muhim ma’lumotlarni tekshiring",
  "discussion.aiFailed": "Ilm AI javob bera olmadi. Xabaringiz saqlandi. Birozdan so‘ng javobda #ilmai bilan qayta so‘rang.",
  "discussion.type": "Yozuv turi",
  "discussion.question": "Savol",
  "discussion.project": "Hamkor izlash",
  "discussion.update": "Yangilik",
  "discussion.prompt": "Nima ustida ishlayapsiz?",
  "discussion.replyPrompt": "Foydali javob yozing",
  "discussion.saving": "Saqlanmoqda…",
  "discussion.post": "Guruhga yozish",
  "discussion.reply": "Javob yuborish",
  "discussion.failed": "Saqlanmadi. Qayta urinib ko‘ring.",
  "discussion.loading": "Muhokama yuklanmoqda…",
  "discussion.empty": "Suhbatni boshlang. Nimani o‘rganayotganingizni va qanday yordam kerakligini ayting.",
  "discussion.noReplies": "Hali javob yo‘q. Birinchi bo‘lib yordam bering.",
  "discussion.resolved": "Hal qilindi",
  "discussion.hideReplies": "Javoblarni yashirish",
  "discussion.replies": "Javoblarni o‘qish / yozish",
  "discussion.reopen": "Savolni qayta ochish",
  "discussion.resolve": "Hal qilindi deb belgilash",
  "discussion.deleteConfirm": "Yozuv va javoblari o‘chirilsinmi? Buni qaytarib bo‘lmaydi.",
  "discussion.delete": "O‘chirish",
  "discussion.refresh": "Yangilash",
  "discussion.older": "Oldingi yozuvlar",
  "nav.hub": "Hamjamiyat",

  'nav.dashboard': 'Boshqaruv paneli',
  'nav.companion': 'AI hamroh',
  'nav.workspaces': 'Ish maydonlari',
  'nav.study': 'Oʻqish',
  'nav.documents': 'Hujjatlar',
  'nav.quizzes': 'Testlar',
  'nav.learningPlan': 'Oʻquv rejasi',
  'nav.gaps': 'Bilim boʻshliqlari',
  'nav.account': 'Hisob',
  'nav.profile': 'Profil',
  'nav.telegram': 'Telegram',
  'nav.mobile.home': 'Bosh',
  'nav.mobile.chat': 'Suhbat',
  'nav.mobile.docs': 'Hujjat',
  'nav.mobile.quiz': 'Test',
  'nav.mobile.groups': 'Guruh',
  'shell.learner': 'Oʻquvchi',
  'shell.logout': 'Chiqish',
  'shell.openMenu': 'Menyuni ochish',
  'shell.closeMenu': 'Menyuni yopish',
  'shell.language': 'Til',
  'shell.toggleTheme': 'Mavzuni almashtirish',

  'action.cancel': 'Bekor qilish',
  'action.save': 'Saqlash',
  'action.delete': 'Oʻchirish',
  'action.join': 'Qoʻshilish',
  'action.joining': 'Qoʻshilmoqda…',
  'action.copy': 'Nusxalash',
  'action.copied': 'Nusxalandi',
  'action.search': 'Qidirish',
  'action.upload': 'Yuklash',
  'action.back': 'Orqaga',

  'ws.title': 'Ish maydonlari',
  'ws.intro':
    'Ish maydoni — bu kurs, laboratoriya yoki oʻquv guruhi oʻz materiallarini birga saqlaydigan joy. Hujjatni shu yerga ulashing va undagi har bir kishi u haqida AI bilan suhbatlasha oladi, oʻzini test qila oladi va oʻquv rejasi tuza oladi.',
  'ws.discover': 'Kashf etish',
  'ws.new': 'Yangi ish maydoni',
  'ws.create.heading': 'Ish maydoni yarating',
  'ws.create.name': 'Nomi',
  'ws.create.namePlaceholder': 'Organik kimyo 201',
  'ws.create.subject': 'Yoʻnalish',
  'ws.create.subjectPlaceholder': 'Kimyo',
  'ws.create.optional': '(ixtiyoriy)',
  'ws.create.purpose': 'Nima uchun?',
  'ws.create.purposePlaceholder':
    'Ikkinchi kurs reaksiya mexanizmlari — konspektlar, oʻtgan yil savollari va masalalar.',
  'ws.create.whoCanFind': 'Kim topa oladi',
  'ws.create.submit': 'Ish maydoni yaratish',
  'ws.create.submitting': 'Yaratilmoqda…',
  'ws.create.failed': 'Ish maydonini yaratib boʻlmadi.',
  'ws.visibility.private': 'Yopiq',
  'ws.visibility.privateHint': 'Faqat siz kod bergan kishilar.',
  'ws.visibility.public': 'Ochiq',
  'ws.visibility.publicHint': 'Kashf etish boʻlimida koʻrinadi, har kim qoʻshila oladi.',
  'ws.join.heading': 'Kod bilan qoʻshilish',
  'ws.join.hint': 'Kimdir sizga sakkiz belgili kod berdimi? Uni shu yerga kiriting.',
  'ws.join.label': 'Qoʻshilish kodi',
  'ws.join.failed': 'Bu kod bilan qoʻshilib boʻlmadi.',
  'ws.empty.title': 'Siz hali birorta ish maydonida emassiz',
  'ws.empty.description':
    'Kursingiz yoki ilmiy guruhingiz uchun yarating, kod bilan qoʻshiling yoki ochiqlarini koʻrib chiqing.',
  'ws.loadFailed': 'Ish maydonlaringizni yuklab boʻlmadi.',
  'ws.members': { other: '{count} aʼzo' },
  'ws.documents': { other: '{count} hujjat' },
  'ws.role.owner': 'egasi',
  'ws.role.admin': 'administrator',
  'ws.role.member': 'aʼzo',

  'discover.title': 'Kashf etish',
  'discover.intro':
    'Boshqa talabalar va tadqiqotchilar ochib qoʻygan ish maydonlari. Birortasiga qoʻshilib, ular ulashgan materiallarni oʻqing va birga oʻqing.',
  'discover.myWorkspaces': 'Mening ish maydonlarim',
  'discover.searchPlaceholder': 'Nomi yoki tavsifi boʻyicha qidirish',
  'discover.searchLabel': 'Ish maydonlarini qidirish',
  'discover.allFields': 'Barcha yoʻnalishlar',
  'discover.empty.title': 'Bu yerda hali ochiq maydon yoʻq',
  'discover.empty.noMatch': 'Bunga mos ochiq ish maydoni topilmadi. Boshqacha qidirib koʻring.',
  'discover.empty.beFirst':
    'Birinchi boʻling — ish maydoni yarating va uni ochiq qilib qoʻying.',
  'discover.empty.action': 'Ish maydoni yaratish',
  'discover.loadFailed': 'Ochiq ish maydonlarini yuklab boʻlmadi.',
  'discover.joinFailed': 'Bu ish maydoniga qoʻshilib boʻlmadi.',
  'discover.shared': '{count} ta ulashilgan',

  'wsd.allWorkspaces': 'Barcha ish maydonlari',
  'wsd.notFound': 'Ish maydoni topilmadi',
  'wsd.notFoundHint': 'U oʻchirilgan boʻlishi yoki siz endi aʼzo boʻlmasligingiz mumkin.',
  'wsd.backToWorkspaces': 'Ish maydonlariga qaytish',
  'wsd.loadFailed': 'Bu ish maydonini yuklab boʻlmadi.',
  'wsd.actionFailed': 'Bu amal bajarilmadi.',
  'wsd.askAI': 'AI dan soʻrash',
  'wsd.quizMe': 'Meni sinab koʻr',
  'wsd.inLibraryNote':
    'Bu yerda ulashilgan hamma narsa allaqachon kutubxonangizda — AI hamroh, testlar va oʻquv rejalari undan foydalana oladi.',
  'wsd.invite.heading': 'Odamlarni taklif qiling',
  'wsd.invite.hint':
    'Shu kodni ulashing. Kodga ega har kim qoʻshila oladi — email kerak emas.',
  'wsd.invite.newCode': 'Yangi kod',
  'wsd.invite.rotateHint': 'Yangi kod yaratsangiz, eskisi ishlamay qoladi.',
  'wsd.material.heading': 'Ulashilgan materiallar ({count})',
  'wsd.material.share': 'Hujjat ulashish',
  'wsd.material.pick': 'Hujjatlaringizdan birini tanlang',
  'wsd.material.nothingLeft': 'Ulashadigan hujjat qolmadi.',
  'wsd.material.uploadFirst': 'Hujjat yuklang',
  'wsd.material.first': 'avval.',
  'wsd.material.empty':
    'Hali hech narsa ulashilmagan. Birinchi hujjatni qoʻshing va hamma undan oʻqiy boshlasin.',
  'wsd.material.sharedByYou': 'Siz ulashgansiz',
  'wsd.material.sharedBy': '{name} ulashgan',
  'wsd.material.someone': 'aʼzo',
  'wsd.material.remove': 'Ish maydonidan olib tashlash',
  'wsd.members.heading': 'Aʼzolar ({count})',
  'wsd.members.joined': '{date} da qoʻshilgan',
  'wsd.members.makeAdmin': 'Administrator qilish',
  'wsd.members.makeMember': 'Aʼzo qilish',
  'wsd.members.remove': 'Ish maydonidan chiqarish',
  'wsd.danger.delete': 'Bu ish maydonini oʻchirish',
  'wsd.danger.leave': 'Bu ish maydonidan chiqish',
  'wsd.danger.deleteHint':
    'Aʼzolar ulashilgan materiallardan mahrum boʻladi. Lekin hech kim oʻz hujjatini yoʻqotmaydi — ular shunchaki yana shaxsiy boʻlib qoladi.',
  'wsd.danger.leaveHint':
    'Boshqalar ulashgan narsalarga kirish huquqini yoʻqotasiz. Oʻzingiz ulashganlar sizda qoladi.',
  'wsd.danger.deleteButton': 'Ish maydonini oʻchirish',
  'wsd.danger.leaveButton': 'Ish maydonidan chiqish',
  'wsd.danger.confirmDelete': '"{name}" oʻchirilsinmi? Buni qaytarib boʻlmaydi.',
  'wsd.danger.confirmLeave': '"{name}" dan chiqasizmi?',

  'docs.title': 'Hujjatlar',
  'docs.all': 'Hammasi',
  'docs.uncategorized': 'Toifalanmagan',
  'docs.sharedWithYou': 'Siz bilan ulashilgan',
  'docs.addToCollection': 'Toʻplamga qoʻshish',
  'docs.changeCollection': 'Toʻplamni oʻzgartirish',
  'docs.collectionPlaceholder': 'Toʻplam nomi',
  'docs.shareWith': 'Ulashish…',
  'docs.shareWithWorkspace': 'Ish maydoniga ulashish',
  'docs.stopSharing': '{name} bilan ulashishni toʻxtatish',
  'docs.stopSharingGeneric': 'ish maydoni',
  'docs.deleteQ': 'Oʻchirilsinmi?',
  'docs.yes': 'Ha',
  'docs.no': 'Yoʻq',
  'docs.openOriginal': 'Asl faylni ochish',
  'docs.chunks': { other: '{count} boʻlak' },
  'docs.loadFailed': 'Hujjatlarni yuklab boʻlmadi',
  'docs.updateFailed': 'Hujjatni yangilab boʻlmadi',
  'docs.shareFailed': 'Hujjatni ulashib boʻlmadi',
  'docs.unshareFailed': 'Ulashishni toʻxtatib boʻlmadi',
};

const ru: Dictionary = {
  "discover.pagination": "Страницы групп",
  "discover.previous": "Назад",
  "discover.next": "Далее",
  "discover.page": "Страница {count}",

  "discussion.title": "Обсуждение",
  "discussion.intro": "Просите помощи, ищите участников проекта и делитесь результатами. Записи видны только участникам группы. Объясняйте решения и указывайте источники.",
  "community.back": "На главную",
  "community.navigation": "Навигация сообщества",
  "community.discussions": "Обсуждения",
  "community.general": "общее",
  "community.questions": "вопросы",
  "community.projects": "проекты",
  "community.updates": "новости",
  "community.resources": "Ресурсы",
  "community.documents": "Общие документы",
  "community.members": "Участники",
  "community.settings": "Настройки сообщества",
  "community.close": "Закрыть",
  "community.botHint": "Напишите #ilmai",
  "community.thread": "Ветка",
  "community.threadHint": "Ответы на это сообщение",
  "community.channelHint": "Сообщения обновляются автоматически",
  "community.openThread": "Открыть ветку",
  "community.welcome": "Добро пожаловать в #{channel}",
  "community.welcomeHint": "Начните разговор с товарищами по команде.",
  "community.message": "Сообщение в #{channel}",
  "community.composerHint": "#ilmai — спросить Ilm AI",
  "community.keyboardHint": "· Enter — отправить · Shift+Enter — новая строка",
  "community.aiPrivacy": "Что видит Ilm AI?",
  "discussion.aiHint": "Напишите #ilmai в записи или ответе, чтобы спросить Ilm AI. Эта ветка будет отправлена нашему ИИ-провайдеру.",
  "discussion.aiThinking": "Ilm AI отвечает…",
  "discussion.aiLabel": "Ответ ИИ · Проверяйте важные сведения",
  "discussion.aiFailed": "Ilm AI не смог ответить. Сообщение сохранено. Попробуйте ещё раз написать #ilmai в ответе чуть позже.",
  "discussion.type": "Тип записи",
  "discussion.question": "Вопрос",
  "discussion.project": "Поиск соавторов",
  "discussion.update": "Обновление",
  "discussion.prompt": "Над чем вы работаете?",
  "discussion.replyPrompt": "Напишите полезный ответ",
  "discussion.saving": "Сохранение…",
  "discussion.post": "Опубликовать",
  "discussion.reply": "Ответить",
  "discussion.failed": "Не удалось сохранить. Попробуйте снова.",
  "discussion.loading": "Загрузка обсуждений…",
  "discussion.empty": "Начните разговор. Расскажите, что изучаете и какая помощь нужна.",
  "discussion.noReplies": "Ответов пока нет. Помогите первым.",
  "discussion.resolved": "Решено",
  "discussion.hideReplies": "Скрыть ответы",
  "discussion.replies": "Читать / добавить ответы",
  "discussion.reopen": "Открыть вопрос снова",
  "discussion.resolve": "Отметить решённым",
  "discussion.deleteConfirm": "Удалить запись и ответы? Это действие нельзя отменить.",
  "discussion.delete": "Удалить",
  "discussion.refresh": "Обновить",
  "discussion.older": "Предыдущие записи",
  "nav.hub": "Сообщество",

  'nav.dashboard': 'Панель',
  'nav.companion': 'ИИ-помощник',
  'nav.workspaces': 'Пространства',
  'nav.study': 'Учёба',
  'nav.documents': 'Документы',
  'nav.quizzes': 'Тесты',
  'nav.learningPlan': 'План обучения',
  'nav.gaps': 'Пробелы в знаниях',
  'nav.account': 'Аккаунт',
  'nav.profile': 'Профиль',
  'nav.telegram': 'Telegram',
  'nav.mobile.home': 'Главная',
  'nav.mobile.chat': 'Чат',
  'nav.mobile.docs': 'Файлы',
  'nav.mobile.quiz': 'Тест',
  'nav.mobile.groups': 'Группы',
  'shell.learner': 'Учащийся',
  'shell.logout': 'Выйти',
  'shell.openMenu': 'Открыть меню',
  'shell.closeMenu': 'Закрыть меню',
  'shell.language': 'Язык',
  'shell.toggleTheme': 'Сменить тему',

  'action.cancel': 'Отмена',
  'action.save': 'Сохранить',
  'action.delete': 'Удалить',
  'action.join': 'Вступить',
  'action.joining': 'Вступаем…',
  'action.copy': 'Копировать',
  'action.copied': 'Скопировано',
  'action.search': 'Искать',
  'action.upload': 'Загрузить',
  'action.back': 'Назад',

  'ws.title': 'Пространства',
  'ws.intro':
    'Пространство — это место, где курс, лаборатория или учебная группа держит свои материалы вместе. Поделитесь документом, и каждый участник сможет обсуждать его с ИИ, проверять себя тестами и строить по нему план обучения.',
  'ws.discover': 'Обзор',
  'ws.new': 'Новое пространство',
  'ws.create.heading': 'Создать пространство',
  'ws.create.name': 'Название',
  'ws.create.namePlaceholder': 'Органическая химия 201',
  'ws.create.subject': 'Область знаний',
  'ws.create.subjectPlaceholder': 'Химия',
  'ws.create.optional': '(необязательно)',
  'ws.create.purpose': 'Для чего оно?',
  'ws.create.purposePlaceholder':
    'Механизмы реакций второго курса — конспекты, прошлые экзамены и задачи.',
  'ws.create.whoCanFind': 'Кто сможет его найти',
  'ws.create.submit': 'Создать пространство',
  'ws.create.submitting': 'Создаём…',
  'ws.create.failed': 'Не удалось создать пространство.',
  'ws.visibility.private': 'Закрытое',
  'ws.visibility.privateHint': 'Только те, кому вы дадите код.',
  'ws.visibility.public': 'Открытое',
  'ws.visibility.publicHint': 'Появится в Обзоре — вступить сможет любой.',
  'ws.join.heading': 'Вступить по коду',
  'ws.join.hint': 'Вам дали код из восьми символов? Введите его здесь.',
  'ws.join.label': 'Код приглашения',
  'ws.join.failed': 'Не удалось вступить по этому коду.',
  'ws.empty.title': 'Вы пока ни в одном пространстве',
  'ws.empty.description':
    'Создайте своё для курса или научной группы, вступите по коду или посмотрите открытые.',
  'ws.loadFailed': 'Не удалось загрузить ваши пространства.',
  'ws.members': {
    one: '{count} участник',
    few: '{count} участника',
    many: '{count} участников',
    other: '{count} участника',
  },
  'ws.documents': {
    one: '{count} документ',
    few: '{count} документа',
    many: '{count} документов',
    other: '{count} документа',
  },
  'ws.role.owner': 'владелец',
  'ws.role.admin': 'админ',
  'ws.role.member': 'участник',

  'discover.title': 'Обзор',
  'discover.intro':
    'Открытые пространства других студентов и исследователей. Вступите, чтобы читать их материалы и учиться вместе с ними.',
  'discover.myWorkspaces': 'Мои пространства',
  'discover.searchPlaceholder': 'Поиск по названию или описанию',
  'discover.searchLabel': 'Поиск пространств',
  'discover.allFields': 'Все области',
  'discover.empty.title': 'Открытых пространств пока нет',
  'discover.empty.noMatch': 'Ничего не найдено. Попробуйте другой запрос.',
  'discover.empty.beFirst':
    'Будьте первым — создайте пространство и сделайте его открытым.',
  'discover.empty.action': 'Создать пространство',
  'discover.loadFailed': 'Не удалось загрузить открытые пространства.',
  'discover.joinFailed': 'Не удалось вступить в это пространство.',
  'discover.shared': 'материалов: {count}',

  'wsd.allWorkspaces': 'Все пространства',
  'wsd.notFound': 'Пространство не найдено',
  'wsd.notFoundHint': 'Возможно, оно удалено или вы больше не участник.',
  'wsd.backToWorkspaces': 'К пространствам',
  'wsd.loadFailed': 'Не удалось загрузить это пространство.',
  'wsd.actionFailed': 'Не получилось.',
  'wsd.askAI': 'Спросить ИИ',
  'wsd.quizMe': 'Проверить себя',
  'wsd.inLibraryNote':
    'Всё, чем здесь поделились, уже в вашей библиотеке — ИИ-помощник, тесты и планы обучения могут это использовать.',
  'wsd.invite.heading': 'Пригласить участников',
  'wsd.invite.hint': 'Поделитесь кодом. По нему вступит любой — почта не нужна.',
  'wsd.invite.newCode': 'Новый код',
  'wsd.invite.rotateHint': 'После создания нового кода старый перестанет работать.',
  'wsd.material.heading': 'Общие материалы ({count})',
  'wsd.material.share': 'Поделиться документом',
  'wsd.material.pick': 'Выберите один из своих документов',
  'wsd.material.nothingLeft': 'Больше нечем поделиться.',
  'wsd.material.uploadFirst': 'Загрузите документ',
  'wsd.material.first': 'сначала.',
  'wsd.material.empty':
    'Пока ничего нет. Добавьте первый документ — и все смогут по нему заниматься.',
  'wsd.material.sharedByYou': 'Поделились вы',
  'wsd.material.sharedBy': 'Поделился(ась) {name}',
  'wsd.material.someone': 'участник',
  'wsd.material.remove': 'Убрать из пространства',
  'wsd.members.heading': 'Участники ({count})',
  'wsd.members.joined': 'Вступил(а) {date}',
  'wsd.members.makeAdmin': 'Сделать админом',
  'wsd.members.makeMember': 'Сделать участником',
  'wsd.members.remove': 'Исключить из пространства',
  'wsd.danger.delete': 'Удалить это пространство',
  'wsd.danger.leave': 'Покинуть это пространство',
  'wsd.danger.deleteHint':
    'Участники потеряют доступ к общим материалам. Но свои загрузки не теряет никто — документы просто снова станут личными.',
  'wsd.danger.leaveHint':
    'Вы потеряете доступ к чужим материалам. Всё, чем поделились вы, вернётся к вам.',
  'wsd.danger.deleteButton': 'Удалить пространство',
  'wsd.danger.leaveButton': 'Покинуть пространство',
  'wsd.danger.confirmDelete': 'Удалить «{name}»? Это необратимо.',
  'wsd.danger.confirmLeave': 'Покинуть «{name}»?',

  'docs.title': 'Документы',
  'docs.all': 'Все',
  'docs.uncategorized': 'Без категории',
  'docs.sharedWithYou': 'Поделились с вами',
  'docs.addToCollection': 'Добавить в подборку',
  'docs.changeCollection': 'Изменить подборку',
  'docs.collectionPlaceholder': 'Название подборки',
  'docs.shareWith': 'Поделиться…',
  'docs.shareWithWorkspace': 'Поделиться с пространством',
  'docs.stopSharing': 'Перестать делиться с «{name}»',
  'docs.stopSharingGeneric': 'пространством',
  'docs.deleteQ': 'Удалить?',
  'docs.yes': 'Да',
  'docs.no': 'Нет',
  'docs.openOriginal': 'Открыть исходный файл',
  'docs.chunks': {
    one: '{count} фрагмент',
    few: '{count} фрагмента',
    many: '{count} фрагментов',
    other: '{count} фрагмента',
  },
  'docs.loadFailed': 'Не удалось загрузить документы',
  'docs.updateFailed': 'Не удалось обновить документ',
  'docs.shareFailed': 'Не удалось поделиться документом',
  'docs.unshareFailed': 'Не удалось прекратить доступ',
};

const DICTIONARIES: Record<Language, Dictionary> = { en, uz, ru };

const pluralRules = new Map<Language, Intl.PluralRules>();

function selectPlural(language: Language, forms: PluralForms, count: number): string {
  let rules = pluralRules.get(language);
  if (!rules) {
    rules = new Intl.PluralRules(language);
    pluralRules.set(language, rules);
  }
  const category = rules.select(count) as keyof PluralForms;
  return forms[category] ?? forms.other;
}

function interpolate(template: string, vars?: TranslateVars): string {
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in vars ? String(vars[name]) : match
  );
}

/**
 * Look up `key` in `language`, falling back to English and finally to the key
 * itself — a missing translation degrades to readable English, never to a blank
 * screen. Pass `count` in `vars` to select a plural form.
 */
export function translate(
  language: Language,
  key: string,
  vars?: TranslateVars
): string {
  const entry = DICTIONARIES[language]?.[key] ?? DICTIONARIES[DEFAULT_LANGUAGE][key];
  if (entry === undefined) return key;

  if (typeof entry === 'string') return interpolate(entry, vars);

  const count = typeof vars?.count === 'number' ? vars.count : 0;
  return interpolate(selectPlural(language, entry, count), vars);
}

/** Locale-aware short date, so dates read naturally in each language. */
export function formatDate(language: Language, value: string | Date): string {
  const date = typeof value === 'string' ? new Date(value) : value;
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleDateString(language === 'uz' ? 'uz-UZ' : language, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}
