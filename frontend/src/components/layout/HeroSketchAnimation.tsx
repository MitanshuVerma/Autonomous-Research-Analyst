import { motion, useReducedMotion } from 'motion/react';

/**
 * Minimalist architectural drafting sheet with an animated angled pencil
 * sketching claims, a supported checkmark, a disputed flag, and a passage highlight.
 */
export function HeroSketchAnimation() {
  const prefersReduced = useReducedMotion();

  return (
    <div
      aria-hidden="true"
      className="relative flex w-full max-w-[440px] items-center justify-center lg:w-[460px] lg:max-w-[500px]"
    >
      <svg
        viewBox="0 0 380 340"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="h-auto w-full overflow-visible"
      >
        {/* Subtle translucent glass sheet fill + hairline border */}
        <motion.rect
          x="36"
          y="22"
          width="308"
          height="296"
          rx="6"
          fill="rgba(11, 14, 22, 0.42)"
          stroke="rgba(226, 232, 240, 0.22)"
          strokeWidth="1"
          initial={prefersReduced ? undefined : { opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.9, ease: [0.23, 1, 0.32, 1] }}
        />

        {/* Back shadow sheet for subtle layered depth */}
        <rect
          x="52"
          y="10"
          width="308"
          height="296"
          rx="6"
          stroke="rgba(226, 232, 240, 0.08)"
          strokeWidth="1"
        />

        {/* Tiny sheet header dots & hairline rule */}
        <circle cx="58" cy="44" r="2.2" fill="rgba(226, 232, 240, 0.35)" />
        <circle cx="70" cy="44" r="2.2" fill="rgba(226, 232, 240, 0.2)" />
        <line
          x1="88"
          y1="44"
          x2="178"
          y2="44"
          stroke="rgba(148, 163, 184, 0.28)"
          strokeWidth="2"
          strokeLinecap="round"
        />
        <line x1="36" y1="62" x2="344" y2="62" stroke="rgba(226, 232, 240, 0.1)" strokeWidth="1" />

        {/* Drafted claim title */}
        <motion.path
          d="M64 94 H238"
          stroke="rgba(241, 245, 249, 0.88)"
          strokeWidth="2.8"
          strokeLinecap="round"
          initial={prefersReduced ? { pathLength: 1 } : { pathLength: 0 }}
          animate={prefersReduced ? { pathLength: 1 } : { pathLength: [0, 1, 1, 0] }}
          transition={{
            duration: 6.8,
            times: [0, 0.14, 0.86, 1],
            repeat: Infinity,
            ease: 'easeInOut',
          }}
        />

        {/* Claim body line 1 */}
        <motion.path
          d="M64 124 H304"
          stroke="rgba(165, 178, 198, 0.65)"
          strokeWidth="1.8"
          strokeLinecap="round"
          initial={prefersReduced ? { pathLength: 1 } : { pathLength: 0 }}
          animate={prefersReduced ? { pathLength: 1 } : { pathLength: [0, 0, 1, 1, 0] }}
          transition={{
            duration: 6.8,
            times: [0, 0.16, 0.32, 0.86, 1],
            repeat: Infinity,
            ease: 'easeInOut',
          }}
        />

        {/* Claim body line 2 */}
        <motion.path
          d="M64 148 H274"
          stroke="rgba(148, 163, 184, 0.52)"
          strokeWidth="1.8"
          strokeLinecap="round"
          initial={prefersReduced ? { pathLength: 1 } : { pathLength: 0 }}
          animate={prefersReduced ? { pathLength: 1 } : { pathLength: [0, 0, 1, 1, 0] }}
          transition={{
            duration: 6.8,
            times: [0, 0.32, 0.45, 0.86, 1],
            repeat: Infinity,
            ease: 'easeInOut',
          }}
        />

        {/* Divider */}
        <line
          x1="64"
          y1="176"
          x2="316"
          y2="176"
          stroke="rgba(226, 232, 240, 0.08)"
          strokeWidth="1"
        />

        {/* Supported evidence row */}
        <motion.rect
          x="64"
          y="194"
          width="252"
          height="32"
          rx="4"
          fill="rgba(34, 197, 94, 0.07)"
          stroke="rgba(74, 222, 128, 0.25)"
          strokeWidth="1"
          initial={prefersReduced ? { opacity: 1 } : { opacity: 0 }}
          animate={prefersReduced ? { opacity: 1 } : { opacity: [0, 0, 1, 1, 0] }}
          transition={{ duration: 6.8, times: [0, 0.46, 0.54, 0.86, 1], repeat: Infinity }}
        />
        <motion.path
          d="M78 210 L84 216 L95 204"
          stroke="#4ADE80"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          initial={prefersReduced ? { pathLength: 1 } : { pathLength: 0 }}
          animate={prefersReduced ? { pathLength: 1 } : { pathLength: [0, 0, 1, 1, 0] }}
          transition={{ duration: 6.8, times: [0, 0.47, 0.55, 0.86, 1], repeat: Infinity }}
        />
        <motion.path
          d="M110 210 H252"
          stroke="rgba(226, 232, 240, 0.72)"
          strokeWidth="1.8"
          strokeLinecap="round"
          initial={prefersReduced ? { pathLength: 1 } : { pathLength: 0 }}
          animate={prefersReduced ? { pathLength: 1 } : { pathLength: [0, 0, 1, 1, 0] }}
          transition={{ duration: 6.8, times: [0, 0.55, 0.67, 0.86, 1], repeat: Infinity }}
        />

        {/* Disputed evidence row */}
        <motion.rect
          x="64"
          y="238"
          width="252"
          height="32"
          rx="4"
          fill="rgba(245, 158, 11, 0.06)"
          stroke="rgba(251, 191, 36, 0.22)"
          strokeWidth="1"
          initial={prefersReduced ? { opacity: 1 } : { opacity: 0 }}
          animate={prefersReduced ? { opacity: 1 } : { opacity: [0, 0, 1, 1, 0] }}
          transition={{ duration: 6.8, times: [0, 0.68, 0.74, 0.86, 1], repeat: Infinity }}
        />
        <motion.circle
          cx="86"
          cy="254"
          r="4.2"
          stroke="#FBBF24"
          strokeWidth="1.6"
          initial={prefersReduced ? { opacity: 1 } : { opacity: 0 }}
          animate={prefersReduced ? { opacity: 1 } : { opacity: [0, 0, 1, 1, 0] }}
          transition={{ duration: 6.8, times: [0, 0.68, 0.75, 0.86, 1], repeat: Infinity }}
        />
        <motion.path
          d="M110 254 H216"
          stroke="rgba(251, 191, 36, 0.62)"
          strokeWidth="1.8"
          strokeLinecap="round"
          initial={prefersReduced ? { pathLength: 1 } : { pathLength: 0 }}
          animate={prefersReduced ? { pathLength: 1 } : { pathLength: [0, 0, 1, 1, 0] }}
          transition={{ duration: 6.8, times: [0, 0.7, 0.8, 0.86, 1], repeat: Infinity }}
        />

        {/* Subtle bottom citation locator bar */}
        <line
          x1="64"
          y1="292"
          x2="148"
          y2="292"
          stroke="rgba(56, 189, 248, 0.45)"
          strokeWidth="2"
          strokeLinecap="round"
        />
        <line
          x1="264"
          y1="292"
          x2="316"
          y2="292"
          stroke="rgba(148, 163, 184, 0.28)"
          strokeWidth="2"
          strokeLinecap="round"
        />

        {/* Crisp angled animated pencil locked precisely to tip at (0, 0) */}
        <motion.g
          initial={prefersReduced ? { x: 216, y: 254 } : { x: 64, y: 94 }}
          animate={
            prefersReduced
              ? { x: 216, y: 254 }
              : {
                  x: [64, 238, 64, 304, 64, 274, 84, 95, 110, 252, 110, 216, 64],
                  y: [94, 94, 124, 124, 148, 148, 216, 204, 210, 210, 254, 254, 94],
                }
          }
          transition={{
            duration: 6.8,
            times: [0, 0.14, 0.16, 0.32, 0.32, 0.45, 0.5, 0.55, 0.56, 0.67, 0.7, 0.8, 1],
            repeat: Infinity,
            ease: 'easeInOut',
          }}
        >
          <g transform="rotate(8)">
            <circle cx="0" cy="0" r="2.8" fill="#38BDF8" opacity="0.92" />
            <path
              d="M0 0 L9 -18 L20 -11 Z"
              fill="#1E2532"
              stroke="rgba(241, 245, 249, 0.92)"
              strokeWidth="1.3"
              strokeLinejoin="round"
            />
            <path
              d="M9 -18 L40 -78 L51 -71 L20 -11 Z"
              fill="#0F141D"
              stroke="rgba(241, 245, 249, 0.86)"
              strokeWidth="1.3"
              strokeLinejoin="round"
            />
            <path d="M14.5 -14.5 L45.5 -74.5" stroke="rgba(148, 163, 184, 0.5)" strokeWidth="1" />
            <path
              d="M40 -78 L44 -86 L55 -79 L51 -71 Z"
              fill="rgba(56, 189, 248, 0.3)"
              stroke="rgba(241, 245, 249, 0.92)"
              strokeWidth="1.3"
              strokeLinejoin="round"
            />
          </g>
        </motion.g>
      </svg>
    </div>
  );
}
