import Link from "next/link";
import { ThemeToggle } from "@/components/theme-toggle";
import { AppLogo } from "@/components/logo";
import {
  ArrowRight,
  BookOpenCheck,
  Users,
  FileText,
  MessageSquareText,
  Sparkles,
} from "lucide-react";

const features = [
  {
    icon: Users,
    title: "Find your study group",
    copy: "Discover public groups by subject, or create a private workspace for your class, lab, or project.",
  },
  {
    icon: MessageSquareText,
    title: "Help one another",
    copy: "Ask questions, explain what you have tried, find collaborators, and share progress with your group.",
  },
  {
    icon: BookOpenCheck,
    title: "Practice mode",
    copy: "Generate mixed quizzes from selected material with explanations and saved performance history.",
  },
  {
    icon: FileText,
    title: "Build a shared library",
    copy: "Bring notes and papers together. Use the AI companion to explore your sources and prepare for your next deadline.",
  },
];

export default function Home() {
  return (
    <main className="min-h-screen bg-background text-foreground">
      <header className="sticky top-0 z-20 border-b border-border/80 bg-background/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center gap-2.5">
            <AppLogo size={36} />
            <span className="font-serif text-lg font-semibold tracking-tight">
              Ilm <span className="text-primary">AI</span>
            </span>
          </Link>
          <nav className="flex items-center gap-2">
            <ThemeToggle />
            <Link
              href="/login"
              className="rounded-md px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-accent hover:text-accent-foreground"
            >
              Sign in
            </Link>
            <Link
              href="/register"
              className="inline-flex items-center rounded-md bg-foreground px-4 py-2 text-sm font-medium text-background hover:opacity-90"
            >
              Start
              <ArrowRight className="ml-2 h-4 w-4" />
            </Link>
          </nav>
        </div>
      </header>

      <section className="mx-auto grid max-w-7xl gap-10 px-4 pb-16 pt-10 sm:px-6 lg:grid-cols-[0.95fr_1.05fr] lg:px-8 lg:pb-20 lg:pt-14">
        <div className="flex flex-col justify-center">
          <div className="mb-5 inline-flex w-fit items-center gap-2 rounded-md border border-primary/20 bg-primary/10 px-3 py-2 text-sm font-medium text-primary">
            <Sparkles className="h-4 w-4" />
            A home for students and researchers
          </div>
          <h1 className="max-w-3xl text-4xl font-semibold tracking-tight text-foreground sm:text-5xl lg:text-6xl">
            Learn together. Build something that matters.
          </h1>
          <p className="mt-5 max-w-2xl text-lg leading-8 text-muted-foreground">
            Find people studying what you study. Work through a difficult course, gather a project team,
            or explore a research question together — with shared materials and AI tools when you need them.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link
              href="/register"
              className="inline-flex h-11 items-center justify-center rounded-md bg-primary px-5 text-sm font-semibold text-primary-foreground shadow-sm shadow-primary/20 hover:opacity-90"
            >
              Join the community
              <ArrowRight className="ml-2 h-4 w-4" />
            </Link>
            <Link
              href="/login"
              className="inline-flex h-11 items-center justify-center rounded-md border border-border bg-background px-5 text-sm font-semibold text-foreground hover:bg-accent hover:text-accent-foreground"
            >
              Find a study group
            </Link>
          </div>
        </div>

        <aside className="self-center rounded-xl border bg-card p-6 sm:p-8">
          <p className="text-xs font-semibold uppercase tracking-widest text-primary">Your next step</p>
          <h2 className="mt-3 font-serif text-2xl">Start with a shared question.</h2>
          <ol className="mt-6 space-y-6">
            {[
              ['Find your people', 'Browse groups by subject, or invite your classmates with a workspace code.'],
              ['Bring your work', 'Share course notes, project resources, or papers you have permission to share.'],
              ['Make progress together', 'Ask for an explanation, reply to a question, or find a partner for your next project.'],
            ].map(([title, copy], index) => (
              <li key={title} className="flex gap-4">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary/10 text-sm text-primary">{index + 1}</span>
                <div><h3 className="font-medium">{title}</h3><p className="mt-1 text-sm leading-6 text-muted-foreground">{copy}</p></div>
              </li>
            ))}
          </ol>
          <p className="mt-6 border-t pt-4 text-xs leading-5 text-muted-foreground">Private groups stay invitation-only. You choose which documents to share.</p>
        </aside>
      </section>

      <section className="border-y border-border bg-background/70">
        <div className="mx-auto grid max-w-7xl gap-4 px-4 py-10 sm:px-6 md:grid-cols-2 lg:grid-cols-4 lg:px-8">
          {features.map((feature) => {
            const Icon = feature.icon;
            return (
              <article key={feature.title} className="rounded-lg border border-border bg-card p-5">
                <Icon className="h-5 w-5 text-primary" />
                <h2 className="mt-4 text-base font-semibold text-foreground">{feature.title}</h2>
                <p className="mt-2 text-sm leading-6 text-muted-foreground">{feature.copy}</p>
              </article>
            );
          })}
        </div>
      </section>
    </main>
  );
}
