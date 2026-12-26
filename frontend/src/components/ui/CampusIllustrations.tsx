/**
 * Bespoke serene university architectural illustrations rendered inline as SVG
 * using CampusFlow's warm ivory, sage green, deep forest, mist blue, and warm sand palette.
 */
export function CampusCourtyardIllustration({ className = "w-full h-full" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 800 540"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      role="img"
      aria-label="Sunlit university courtyard and library arches"
    >
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="800" y2="380" gradientUnits="userSpaceOnUse">
          <stop stopColor="#E1E9F4" />
          <stop offset="0.55" stopColor="#EFF2EC" />
          <stop offset="1" stopColor="#F7F2E8" />
        </linearGradient>
        <linearGradient id="sunGlow" x1="620" y1="60" x2="360" y2="320" gradientUnits="userSpaceOnUse">
          <stop stopColor="#FFFBF0" stopOpacity="0.9" />
          <stop offset="1" stopColor="#FFFBF0" stopOpacity="0" />
        </linearGradient>
        <linearGradient id="stone" x1="0" y1="150" x2="0" y2="420" gradientUnits="userSpaceOnUse">
          <stop stopColor="#F6F1E8" />
          <stop offset="1" stopColor="#EBDDC9" />
        </linearGradient>
        <linearGradient id="lawn" x1="0" y1="390" x2="800" y2="540" gradientUnits="userSpaceOnUse">
          <stop stopColor="#DCE8DF" />
          <stop offset="1" stopColor="#C4D7C9" />
        </linearGradient>
        <linearGradient id="foliageDark" x1="0" y1="0" x2="0" y2="1">
          <stop stopColor="#5D8270" />
          <stop offset="1" stopColor="#416354" />
        </linearGradient>
      </defs>

      {/* Sky & morning light */}
      <rect width="800" height="540" rx="28" fill="url(#sky)" />
      <circle cx="630" cy="110" r="170" fill="url(#sunGlow)" />
      <circle cx="635" cy="112" r="44" fill="#FFFDF7" opacity="0.88" />

      {/* Distant gentle hills */}
      <path d="M0 370 Q200 320 420 360 T800 340 V540 H0Z" fill="#D5E1D9" opacity="0.65" />

      {/* Main library pavilion */}
      <rect x="130" y="196" width="540" height="205" rx="6" fill="url(#stone)" />
      {/* Roof cornice */}
      <path d="M108 196 L400 132 L692 196 Z" fill="#E3D4BE" />
      <path d="M128 196 L400 142 L672 196 Z" fill="#EFE4D3" />
      <rect x="120" y="194" width="560" height="12" rx="3" fill="#DCCBB2" />
      {/* Subtle roof clock / emblem circle */}
      <circle cx="400" cy="172" r="13" fill="#FBF8F2" stroke="#BFA98B" strokeWidth="2" />
      <path d="M400 165 V172 L405 175" stroke="#416354" strokeWidth="2" strokeLinecap="round" />

      {/* Upper clerestory windows */}
      {[175, 255, 335, 425, 505, 585].map((x) => (
        <rect key={x} x={x} y="222" width="38" height="44" rx="19" fill="#C9D7E5" opacity="0.85" />
      ))}

      {/* Lower cloister arches */}
      {[160, 240, 320, 400, 480, 560].map((x) => (
        <g key={x}>
          <path d={`M${x} 401 V328 A30 30 0 0 1 ${x + 60} 328 V401 Z`} fill="#416354" opacity="0.16" />
          <path d={`M${x + 8} 401 V332 A22 22 0 0 1 ${x + 52} 332 V401 Z`} fill="#F4EFE6" opacity="0.55" />
        </g>
      ))}
      {/* Central doorway highlight */}
      <path d="M366 401 V324 A34 34 0 0 1 434 324 V401 Z" fill="#416354" opacity="0.72" />
      <path d="M376 401 V328 A24 24 0 0 1 424 328 V401 Z" fill="#F7EBD5" opacity="0.32" />

      {/* Steps */}
      <rect x="330" y="399" width="140" height="8" rx="2" fill="#E6D8C4" />
      <rect x="310" y="407" width="180" height="8" rx="2" fill="#DED0BA" />

      {/* Foreground courtyard lawn */}
      <path d="M0 400 H800 V540 H0Z" fill="url(#lawn)" />

      {/* Serene stone walkway */}
      <path d="M350 415 H450 L530 540 H270 Z" fill="#F5F3EC" />
      <path d="M356 415 H444 L518 540 H282 Z" fill="#EFEBE0" opacity="0.65" />

      {/* Framed trees left */}
      <rect x="86" y="330" width="12" height="90" rx="6" fill="#8B7D6B" opacity="0.6" />
      <circle cx="72" cy="300" r="68" fill="url(#foliageDark)" opacity="0.88" />
      <circle cx="122" cy="316" r="52" fill="#789D89" opacity="0.88" />
      <circle cx="48" cy="336" r="46" fill="#8EB09C" opacity="0.85" />

      {/* Framed trees right */}
      <rect x="706" y="338" width="12" height="84" rx="6" fill="#8B7D6B" opacity="0.6" />
      <circle cx="726" cy="305" r="74" fill="url(#foliageDark)" opacity="0.86" />
      <circle cx="672" cy="322" r="50" fill="#789D89" opacity="0.86" />
      <circle cx="760" cy="348" r="44" fill="#9BB9A7" opacity="0.84" />

      {/* Soft foreground shrubs */}
      <ellipse cx="195" cy="436" rx="56" ry="22" fill="#97B6A2" opacity="0.7" />
      <ellipse cx="608" cy="442" rx="62" ry="24" fill="#97B6A2" opacity="0.7" />

      {/* Soft birds */}
      <path d="M235 110 Q242 103 249 110 Q256 103 263 110" stroke="#416354" strokeWidth="1.6" strokeLinecap="round" opacity="0.35" />
      <path d="M275 94 Q280 89 285 94 Q290 89 295 94" stroke="#416354" strokeWidth="1.4" strokeLinecap="round" opacity="0.28" />
    </svg>
  );
}

export function CampusArchIllustration({ className = "w-full h-full" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 540 720"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      role="img"
      aria-label="Peaceful university cloister archway bathed in sunlight"
    >
      <defs>
        <linearGradient id="authBg" x1="0" y1="0" x2="540" y2="720" gradientUnits="userSpaceOnUse">
          <stop stopColor="#E1E9F4" />
          <stop offset="0.5" stopColor="#DCE8DF" />
          <stop offset="1" stopColor="#EBDDC9" />
        </linearGradient>
        <linearGradient id="archLight" x1="270" y1="120" x2="270" y2="610" gradientUnits="userSpaceOnUse">
          <stop stopColor="#FFFDF8" />
          <stop offset="0.6" stopColor="#EFF4F0" />
          <stop offset="1" stopColor="#DCE8DF" />
        </linearGradient>
      </defs>

      <rect width="540" height="720" fill="url(#authBg)" />

      {/* Outer sandstone facade */}
      <rect x="44" y="64" width="452" height="656" rx="24" fill="#F2E9DB" opacity="0.88" />
      {/* Grand central arch opening */}
      <path d="M116 720 V290 A154 154 0 0 1 424 290 V720 Z" fill="url(#archLight)" />
      {/* Inner depth arch */}
      <path d="M148 720 V302 A122 122 0 0 1 392 302 V720 Z" fill="#E3ECE6" opacity="0.72" />
      {/* Distant courtyard tree */}
      <circle cx="270" cy="410" r="88" fill="#8FB19D" opacity="0.55" />
      <circle cx="322" cy="442" r="62" fill="#5D8270" opacity="0.45" />
      <circle cx="220" cy="452" r="56" fill="#A9C4B3" opacity="0.6" />
      {/* Horizon walkway */}
      <path d="M116 588 H424 V720 H116 Z" fill="#DCE8DF" opacity="0.75" />
      <path d="M236 588 H304 L356 720 H184 Z" fill="#F7F8F4" opacity="0.92" />

      {/* Subtle dappled sunlight beams */}
      <polygon points="150,240 270,180 420,588 260,588" fill="#FFFFFF" opacity="0.22" />

      {/* Architectural pillar linework */}
      <rect x="96" y="280" width="20" height="440" fill="#E5D6BF" />
      <rect x="424" y="280" width="20" height="440" fill="#E5D6BF" />
      <rect x="86" y="274" width="40" height="12" rx="4" fill="#D6C4A8" />
      <rect x="414" y="274" width="40" height="12" rx="4" fill="#D6C4A8" />

      {/* Gentle botanical ivy accent */}
      <circle cx="116" cy="180" r="24" fill="#638973" opacity="0.42" />
      <circle cx="142" cy="154" r="18" fill="#92B19B" opacity="0.45" />
      <circle cx="426" cy="202" r="26" fill="#638973" opacity="0.38" />
      <circle cx="400" cy="172" r="16" fill="#92B19B" opacity="0.42" />
    </svg>
  );
}

export function EmptyStateArt() {
  return (
    <svg viewBox="0 0 180 120" className="mx-auto h-28 w-44" fill="none" aria-hidden="true">
      <ellipse cx="90" cy="96" rx="64" ry="14" fill="#DCE8DF" opacity="0.7" />
      <rect x="52" y="26" width="76" height="68" rx="14" fill="#FFFFFF" stroke="#C1D5C6" strokeWidth="1.5" />
      <rect x="66" y="42" width="48" height="6" rx="3" fill="#DCE8DF" />
      <rect x="66" y="56" width="36" height="6" rx="3" fill="#E1E9F4" />
      <rect x="66" y="70" width="42" height="6" rx="3" fill="#EBDDC9" />
      <circle cx="122" cy="30" r="13" fill="#416354" />
      <path d="M117 30 L120.5 33.5 L127.5 26.5" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
