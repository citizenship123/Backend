'use client';

import { BookOpenCheck, Brain, CalendarDays, MessageSquareText, Mic, Send } from 'lucide-react';
import { useI18n } from '@/components/i18n-provider';
import { AnimatedLogo } from '@/components/logo';

const CHIPS = [
  { labelKey: 'landing.chip.cited', Icon: MessageSquareText },
  { labelKey: 'landing.chip.voice', Icon: Mic },
  { labelKey: 'landing.chip.quizzes', Icon: BookOpenCheck },
  { labelKey: 'landing.chip.plans', Icon: CalendarDays },
  { labelKey: 'landing.chip.telegram', Icon: Send },
  { labelKey: 'landing.chip.gaps', Icon: Brain },
];

const TWINKLES = [
  'left-[18%] top-[26%] h-1.5 w-1.5 bg-primary/60',
  'right-[20%] top-[38%] h-1 w-1 bg-teal-400/70',
  'left-[28%] bottom-[24%] h-1 w-1 bg-primary/50',
  'right-[26%] bottom-[32%] h-1.5 w-1.5 bg-teal-400/60',
  'left-[44%] top-[16%] h-1 w-1 bg-teal-400/60',
];

// Radius of the chip orbit and shared duration for the spin / counter-spin.
const CHIP_R = 208;
const ORBIT_MS = 46000;

/**
 * Rich landing-hero visual: the mascot centrepiece with a rotating gradient
 * colour wash, dot-grid texture, drifting glows, concentric rings with
 * travelling dots, a halo, twinkles, and six icon chips that ORBIT the mascot
 * (kept upright by a counter-rotation). Purely visual; motion-safe.
 */
export function HeroVisual() {
  const { t } = useI18n();
  return (
    <div className="relative flex min-h-[480px] items-center justify-center overflow-hidden lg:min-h-[600px]">
      <style>{`
        @keyframes hvA { 0%,100% { transform: translate(0,0) scale(1); } 50% { transform: translate(30px,-26px) scale(1.15); } }
        @keyframes hvB { 0%,100% { transform: translate(0,0) scale(1); } 50% { transform: translate(-32px,24px) scale(1.12); } }
        @keyframes hvSpin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
        @keyframes hvSpinR { from { transform: rotate(0deg); } to { transform: rotate(-360deg); } }
        @keyframes hvTwinkle { 0%,100% { opacity: .25; transform: scale(.8); } 50% { opacity: 1; transform: scale(1.25); } }
        @keyframes hvHalo { 0%,100% { opacity: .5; transform: scale(.95); } 50% { opacity: .9; transform: scale(1.1); } }
        .hv-a { animation: hvA 15s ease-in-out infinite; }
        .hv-b { animation: hvB 18s ease-in-out infinite; }
        .hv-wash { animation: hvSpin 46s linear infinite; }
        .hv-cw { animation: hvSpin 22s linear infinite; }
        .hv-cw2 { animation: hvSpin 34s linear infinite; }
        .hv-ccw { animation: hvSpinR 30s linear infinite; }
        .hv-tw { animation: hvTwinkle 3.5s ease-in-out infinite; }
        .hv-halo { animation: hvHalo 6s ease-in-out infinite; }
        .hv-orbit { animation: hvSpin ${ORBIT_MS}ms linear infinite; }
        .hv-orbit-counter { animation: hvSpinR ${ORBIT_MS}ms linear infinite; }
        .hv-grid {
          background-image: radial-gradient(circle at center, hsl(var(--border)) 1px, transparent 1.4px);
          background-size: 26px 26px;
          -webkit-mask-image: radial-gradient(ellipse at center, #000 26%, transparent 74%);
          mask-image: radial-gradient(ellipse at center, #000 26%, transparent 74%);
          opacity: .55;
        }
        @media (prefers-reduced-motion: reduce) {
          .hv-a,.hv-b,.hv-wash,.hv-cw,.hv-cw2,.hv-ccw,.hv-tw,.hv-halo,.hv-orbit,.hv-orbit-counter { animation: none; }
        }
      `}</style>

      {/* Rotating gradient colour wash + dot-grid texture + drifting glows */}
      <div
        className="hv-wash absolute h-[540px] w-[540px] rounded-full blur-[90px]"
        style={{
          opacity: 0.5,
          background:
            'conic-gradient(from 0deg, hsl(var(--primary) / 0.55), rgb(20 184 166 / 0.45), hsl(var(--primary) / 0.4), rgb(20 184 166 / 0.5), hsl(var(--primary) / 0.55))',
        }}
        aria-hidden="true"
      />
      <div className="hv-grid absolute inset-0" aria-hidden="true" />
      <div className="hv-a absolute left-[6%] top-[8%] h-56 w-56 rounded-full bg-primary/30 blur-3xl" aria-hidden="true" />
      <div className="hv-b absolute bottom-[8%] right-[4%] h-64 w-64 rounded-full bg-teal-500/25 blur-3xl" aria-hidden="true" />

      {/* Concentric rings + travelling dots */}
      <div className="absolute h-[500px] w-[500px] rounded-full border border-border/40" aria-hidden="true" />
      <div className="hv-cw absolute h-[500px] w-[500px]" aria-hidden="true">
        <span className="absolute left-1/2 top-0 h-2.5 w-2.5 -translate-x-1/2 rounded-full bg-primary shadow-[0_0_14px_2px] shadow-primary/70" />
      </div>
      <div className="absolute h-[390px] w-[390px] rounded-full border border-dashed border-border/60" aria-hidden="true" />
      <div className="hv-ccw absolute h-[390px] w-[390px]" aria-hidden="true">
        <span className="absolute left-1/2 top-0 h-2 w-2 -translate-x-1/2 rounded-full bg-teal-400 shadow-[0_0_12px_2px] shadow-teal-400/70" />
      </div>
      <div className="absolute h-[290px] w-[290px] rounded-full border border-border/50" aria-hidden="true" />

      {/* Twinkling accents */}
      {TWINKLES.map((t, i) => (
        <span key={i} className={`hv-tw absolute rounded-full ${t}`} style={{ animationDelay: `${i * 0.7}s` }} aria-hidden="true" />
      ))}

      {/* Mascot halo + centrepiece */}
      <div className="hv-halo absolute h-[224px] w-[224px] rounded-[2.75rem] bg-primary/25 blur-2xl" aria-hidden="true" />
      <AnimatedLogo size={200} />

      {/* Orbiting icon chips — the group spins; each chip counter-spins to stay upright */}
      <div className="pointer-events-none absolute inset-0 flex items-center justify-center" aria-hidden="true">
        <div className="relative" style={{ width: CHIP_R * 2, height: CHIP_R * 2 }}>
          <div className="hv-orbit absolute inset-0">
            {CHIPS.map(({ labelKey, Icon }, i) => (
              <div key={labelKey} className="absolute inset-0" style={{ transform: `rotate(${i * 60}deg)` }}>
                <div className="absolute left-1/2 top-0 -translate-x-1/2 -translate-y-1/2">
                  <div style={{ transform: `rotate(${-i * 60}deg)` }}>
                    <span className="hv-orbit-counter inline-flex items-center gap-2 whitespace-nowrap rounded-full border bg-card/90 px-4 py-2.5 text-sm font-medium text-foreground shadow-lg shadow-black/10 backdrop-blur">
                      <Icon className="h-4 w-4 text-primary" aria-hidden="true" />
                      {t(labelKey)}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
