'use client';

import { CSSProperties, useEffect, useRef, useState } from 'react';
import { Bot, ShieldCheck } from 'lucide-react';

const TODAY = ['Read: Chapter 2', 'Quiz: core ideas', 'Review weak terms'];
const STATS: ReadonlyArray<readonly [string, string]> = [
  ['Documents', '12'],
  ['Quiz score', '82%'],
  ['Plan', 'Day 8'],
];
const GAPS = [
  { label: 'Model evaluation', pct: 74 },
  { label: 'Overfitting', pct: 48 },
  { label: 'Feature scaling', pct: 62 },
];

// Small helper so we can pass a CSS custom property (--d) without TS complaints.
const withDelay = (ms: number, extra: CSSProperties = {}): CSSProperties =>
  ({ ['--d' as string]: `${ms}ms`, ...extra });

/**
 * Cursor-reactive 3D preview of the learning workspace for the landing hero.
 * Perspective tilt follows the pointer, cards sit at different depths, content
 * rises in on mount, and the gap bars fill. All motion is disabled under
 * prefers-reduced-motion.
 */
export function HeroMockup() {
  const wrapRef = useRef<HTMLDivElement>(null);
  const reduced = useRef(false);
  const [tilt, setTilt] = useState({ rx: 0, ry: 0 });
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    reduced.current =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    setMounted(true);
  }, []);

  const onMove = (e: React.MouseEvent) => {
    if (reduced.current || !wrapRef.current) return;
    const r = wrapRef.current.getBoundingClientRect();
    const px = (e.clientX - r.left) / r.width - 0.5;
    const py = (e.clientY - r.top) / r.height - 0.5;
    setTilt({ rx: -py * 7, ry: px * 9 });
  };
  const onLeave = () => setTilt({ rx: 0, ry: 0 });

  const preserve: CSSProperties = { transformStyle: 'preserve-3d' };

  return (
    <div
      ref={wrapRef}
      onMouseMove={onMove}
      onMouseLeave={onLeave}
      style={{ perspective: '1400px' }}
    >
      <style>{`
        @keyframes hmRise { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: translateY(0); } }
        .hm-rise { opacity: 0; animation: hmRise .6s cubic-bezier(.16,.84,.44,1) forwards; animation-delay: var(--d, 0ms); }
        .hm-bar > i { display: block; height: 100%; width: 0; border-radius: 9999px; transition: width 1.1s cubic-bezier(.16,.84,.44,1); transition-delay: var(--d, 400ms); }
        @keyframes hmFloat { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-10px); } }
        .hm-float { animation: hmFloat 5s ease-in-out infinite; will-change: transform; }
        @media (prefers-reduced-motion: reduce) {
          .hm-rise { opacity: 1; animation: none; }
          .hm-bar > i { transition: none; }
          .hm-float { animation: none; }
        }
      `}</style>

      <div className="hm-float" style={preserve}>
      <div
        style={{
          ...preserve,
          transform: `rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)`,
          transition: 'transform 220ms ease-out',
        }}
      >
        <div className="rounded-2xl border bg-card p-3 shadow-2xl shadow-primary/10" style={preserve}>
          <div className="flex min-h-[500px] flex-col overflow-hidden rounded-xl border bg-muted/30" style={preserve}>
            {/* Title bar */}
            <div
              className="flex h-12 items-center justify-between border-b bg-background px-4"
              style={{ transform: 'translateZ(24px)' }}
            >
              <div className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-red-400" />
                <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
                <span className="h-2.5 w-2.5 rounded-full bg-teal-500" />
              </div>
              <div className="font-serif text-xs font-medium text-muted-foreground">Learning workspace</div>
            </div>

            <div className="grid flex-1 gap-0 md:grid-cols-[210px_1fr]" style={preserve}>
              {/* Today rail */}
              <aside className="hidden border-r bg-background p-4 md:block" style={{ transform: 'translateZ(14px)' }}>
                <div className="mb-5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Today</div>
                {TODAY.map((item, i) => (
                  <div
                    key={item}
                    className="hm-rise mb-3 rounded-lg border bg-muted/40 p-3"
                    style={withDelay(150 + i * 110)}
                  >
                    <div className="text-xs font-semibold text-muted-foreground">0{i + 1}</div>
                    <div className="mt-1 text-sm font-medium text-foreground">{item}</div>
                  </div>
                ))}
              </aside>

              {/* Main column */}
              <div className="space-y-4 p-4" style={preserve}>
                <div className="grid gap-3 sm:grid-cols-3" style={{ transform: 'translateZ(28px)' }}>
                  {STATS.map(([label, value], i) => (
                    <div
                      key={label}
                      className="hm-rise rounded-xl border bg-background p-4 shadow-sm"
                      style={withDelay(250 + i * 90)}
                    >
                      <div className="text-xs font-medium text-muted-foreground">{label}</div>
                      <div className="mt-1.5 font-serif text-2xl font-semibold tabular-nums text-foreground">{value}</div>
                    </div>
                  ))}
                </div>

                {/* Companion answer — lifted forward the most */}
                <div
                  className="hm-rise rounded-xl border bg-background p-4 shadow-md"
                  style={withDelay(540, { transform: 'translateZ(48px)' })}
                >
                  <div className="mb-3 flex items-center justify-between">
                    <div>
                      <div className="font-serif text-sm font-medium text-foreground">Companion answer</div>
                      <div className="text-xs text-muted-foreground">Grounded in uploaded material</div>
                    </div>
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
                      <Bot className="h-4 w-4" aria-hidden="true" />
                    </span>
                  </div>
                  <p className="text-sm leading-6 text-muted-foreground">
                    Supervised learning uses labeled examples to map inputs to outputs. Review source [2]
                    before the next quiz.
                  </p>
                  <div className="mt-4 inline-flex items-center gap-1 rounded-full bg-primary/10 px-3 py-1 text-xs font-medium text-primary">
                    [2] Machine Learning Notes · p.4
                  </div>
                </div>

                {/* Knowledge gaps */}
                <div
                  className="hm-rise rounded-xl border bg-background p-4 shadow-sm"
                  style={withDelay(640, { transform: 'translateZ(20px)' })}
                >
                  <div className="mb-3 flex items-center justify-between">
                    <div className="font-serif text-sm font-medium text-foreground">Knowledge gaps</div>
                    <ShieldCheck className="h-5 w-5 text-teal-600 dark:text-teal-400" aria-hidden="true" />
                  </div>
                  <div className="space-y-3">
                    {GAPS.map((g, i) => (
                      <div key={g.label} className="grid grid-cols-[1fr_96px] items-center gap-3">
                        <span className="text-sm text-muted-foreground">{g.label}</span>
                        <div className="hm-bar h-2 rounded-full bg-muted">
                          <i
                            className="bg-teal-500"
                            style={withDelay(760 + i * 130, { width: mounted ? `${g.pct}%` : 0 })}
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
      </div>
      </div>
    </div>
  );
}
