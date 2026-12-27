import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

function base(props: IconProps): IconProps {
  return {
    width: 16,
    height: 16,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.6,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    "aria-hidden": true,
    focusable: false,
    ...props,
  };
}

/** Matches public/favicon.svg: the parrot's head on an indigo square. */
export function MidasMark(props: IconProps) {
  return (
    <svg
      width={28}
      height={28}
      viewBox="0 0 32 32"
      aria-hidden="true"
      focusable="false"
      {...props}
    >
      <rect fill="#0B1325" width="32" height="32" rx="7" />
      <circle fill="#3FAE63" cx="14.5" cy="16" r="10" />
      <path fill="none" stroke="#E58A9B" strokeWidth="2.25" d="M5.5 20.5C9 26 19 27 23 22" />
      <path fill="#D8432F" d="M22 12C28.5 11.5 31 17 26.5 23C26 19.5 24.5 18 21 18Z" />
      <circle fill="#fff" cx="17" cy="13" r="3" />
      <circle fill="#0B1325" cx="17.6" cy="13.2" r="1.6" />
    </svg>
  );
}

/** Minimal outline silhouette for a pledged jewel. */
export function JewelIcon({ name, ...props }: IconProps & { name: string }) {
  const lower = name.toLowerCase();
  if (lower.includes("bangle")) {
    return (
      <svg {...base(props)}>
        <circle cx="9.5" cy="12" r="5.5" />
        <circle cx="14.5" cy="12" r="5.5" />
      </svg>
    );
  }
  if (lower.includes("necklace")) {
    return (
      <svg {...base(props)}>
        <path d="M5 6c0 6 3.2 10 7 10s7-4 7-10" />
        <circle cx="12" cy="18.25" r="2.25" />
      </svg>
    );
  }
  if (lower.includes("chain")) {
    return (
      <svg {...base(props)}>
        <ellipse cx="6" cy="7" rx="3.6" ry="2.4" transform="rotate(45 6 7)" />
        <ellipse cx="12" cy="13" rx="3.6" ry="2.4" transform="rotate(45 12 13)" />
        <ellipse cx="18" cy="19" rx="3.6" ry="2.4" transform="rotate(45 18 19)" />
      </svg>
    );
  }
  if (lower.includes("ring")) {
    return (
      <svg {...base(props)}>
        <circle cx="12" cy="14" r="5.5" />
        <path d="M9.5 6.5 12 4l2.5 2.5L12 9z" />
      </svg>
    );
  }
  return (
    <svg {...base(props)}>
      <path d="M6 4h12l4 5-10 11L2 9z" />
      <path d="M2 9h20" />
    </svg>
  );
}

export function MicIcon(props: IconProps) {
  return (
    <svg {...base(props)}>
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0" />
      <path d="M12 18v3" />
      <path d="M9 21h6" />
    </svg>
  );
}

export function VolumeIcon(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M11 5 6 9H3v6h3l5 4z" />
      <path d="M15.5 8.5a5 5 0 0 1 0 7" />
      <path d="M18.8 5.8a9 9 0 0 1 0 12.4" />
    </svg>
  );
}

export function VolumeOffIcon(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M11 5 6 9H3v6h3l5 4z" />
      <path d="m22 9-6 6" />
      <path d="m16 9 6 6" />
    </svg>
  );
}

export function UndoIcon(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M9 14 4 9l5-5" />
      <path d="M20 20v-7a4 4 0 0 0-4-4H4" />
    </svg>
  );
}

export function RefreshIcon(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M21 12a9 9 0 1 1-2.64-6.36" />
      <path d="M21 3v6h-6" />
    </svg>
  );
}

export function CopyIcon(props: IconProps) {
  return (
    <svg {...base(props)}>
      <rect x="9" y="9" width="11" height="11" rx="2" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
    </svg>
  );
}

export function CheckIcon(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="m5 12 4.5 4.5L19 7" />
    </svg>
  );
}

export function LockIcon(props: IconProps) {
  return (
    <svg {...base(props)}>
      <rect x="5" y="11" width="14" height="10" rx="2" />
      <path d="M8 11V8a4 4 0 0 1 8 0v3" />
    </svg>
  );
}
