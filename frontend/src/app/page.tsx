import Link from "next/link";
import { ThemeToggle } from "@/components/theme-toggle";
import {
  ArrowRight,
  BookOpenCheck,
  Bot,
  CalendarDays,
  CheckCircle2,
  FileText,
  MessageSquareText,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

const features = [
  {
    icon: FileText,
    title: "Personal knowledge base",
    copy: "Upload PDFs, notes, transcripts, and text. Ilm AI organizes them into searchable study material.",
  },
  {
    icon: MessageSquareText,
    title: "Grounded companion chat",
    copy: "Ask in English, Uzbek, or Russian and get answers tied back to your own source sections.",
  },
  {
    icon: BookOpenCheck,
    title: "Practice mode",
    copy: "Generate mixed quizzes from selected material with explanations and saved performance history.",
  },
  {
    icon: CalendarDays,
    title: "Adaptive planning",
    copy: "Turn goals, target dates, and knowledge gaps into practical day-by-day learning plans.",
  },
];

const workflow = [
  "Upload your material",
  "Ask questions with citations",
  "Practice weak concepts",
  "Follow a realistic plan",
];

export default function Home() {
  return (
    <main className="min-h-screen bg-background text-foreground">
      <header className="sticky top-0 z-20 border-b border-border/80 bg-background/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-[10px] bg-primary font-serif text-lg font-semibold text-primary-foreground shadow-sm">
              I
            </span>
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
            Study from your own materials
          </div>
          <h1 className="max-w-3xl text-4xl font-semibold tracking-tight text-foreground sm:text-5xl lg:text-6xl">
            Ilm AI turns your documents into a working study system.
          </h1>
          <p className="mt-5 max-w-2xl text-lg leading-8 text-muted-foreground">
            Bring textbooks, notes, reports, or transcripts. Get grounded answers, practice questions,
            knowledge-gap feedback, and a plan that fits your deadline.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link
              href="/register"
              className="inline-flex h-11 items-center justify-center rounded-md bg-primary px-5 text-sm font-semibold text-primary-foreground shadow-sm shadow-primary/20 hover:opacity-90"
            >
              Create account
              <ArrowRight className="ml-2 h-4 w-4" />
            </Link>
            <Link
              href="/login"
              className="inline-flex h-11 items-center justify-center rounded-md border border-border bg-background px-5 text-sm font-semibold text-foreground hover:bg-accent hover:text-accent-foreground"
            >
              Open workspace
            </Link>
          </div>
          <div className="mt-8 grid max-w-2xl gap-3 sm:grid-cols-2">
            {workflow.map((item) => (
              <div key={item} className="flex items-center gap-2 text-sm text-muted-foreground">
                <CheckCircle2 className="h-4 w-4 text-teal-500" />
                {item}
              </div>
            ))}
          </div>
        </div>

        <div className="min-h-[520px] rounded-lg border border-border bg-card p-3 shadow-xl shadow-black/5">
          <div className="flex h-full flex-col overflow-hidden rounded-md border border-border bg-muted/30">
            <div className="flex h-12 items-center justify-between border-b border-border bg-background px-4">
              <div className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-red-400" />
                <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
                <span className="h-2.5 w-2.5 rounded-full bg-teal-500" />
              </div>
              <div className="text-xs font-medium text-muted-foreground">Learning workspace</div>
            </div>
            <div className="grid flex-1 gap-0 md:grid-cols-[210px_1fr]">
              <aside className="hidden border-r border-border bg-background p-4 md:block">
                <div className="mb-5 text-xs font-semibold uppercase text-muted-foreground">Today</div>
                {["Read: Chapter 2", "Quiz: core ideas", "Review weak terms"].map((item, index) => (
                  <div key={item} className="mb-3 rounded-md border border-border bg-muted/40 p-3">
                    <div className="text-xs font-semibold text-muted-foreground">0{index + 1}</div>
                    <div className="mt-1 text-sm font-medium text-foreground">{item}</div>
                  </div>
                ))}
              </aside>
              <div className="space-y-4 p-4">
                <div className="grid gap-3 sm:grid-cols-3">
                  {[
                    ["Documents", "12"],
                    ["Quiz score", "82%"],
                    ["Plan", "Day 8"],
                  ].map(([label, value]) => (
                    <div key={label} className="rounded-md border border-border bg-background p-4">
                      <div className="text-xs font-medium text-muted-foreground">{label}</div>
                      <div className="mt-2 text-2xl font-semibold text-foreground">{value}</div>
                    </div>
                  ))}
                </div>
                <div className="rounded-md border border-border bg-background p-4">
                  <div className="mb-3 flex items-center justify-between">
                    <div>
                      <div className="text-sm font-semibold text-foreground">Companion answer</div>
                      <div className="text-xs text-muted-foreground">Grounded in uploaded material</div>
                    </div>
                    <Bot className="h-5 w-5 text-primary" />
                  </div>
                  <p className="text-sm leading-6 text-muted-foreground">
                    The section explains that supervised learning uses labeled examples to map inputs to outputs.
                    Review source [2] before practicing the next quiz.
                  </p>
                  <div className="mt-4 rounded-md bg-primary/10 p-3 text-xs text-primary">
                    [2] Machine Learning Notes, page 4
                  </div>
                </div>
                <div className="rounded-md border border-border bg-background p-4">
                  <div className="mb-3 flex items-center justify-between">
                    <div className="text-sm font-semibold text-foreground">Knowledge gaps</div>
                    <ShieldCheck className="h-5 w-5 text-teal-500" />
                  </div>
                  <div className="space-y-3">
                    {["Model evaluation", "Overfitting", "Feature scaling"].map((gap, index) => (
                      <div key={gap} className="grid grid-cols-[1fr_96px] items-center gap-3">
                        <span className="text-sm text-muted-foreground">{gap}</span>
                        <div className="h-2 rounded-full bg-muted">
                          <div
                            className="h-2 rounded-full bg-teal-500"
                            style={{ width: `${[74, 48, 62][index]}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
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
