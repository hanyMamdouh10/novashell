import React from "react";
import { TechIcon } from "./motionKit";

export type BrandKey =
  | "aws"
  | "docker"
  | "kubernetes"
  | "linux"
  | "python"
  | "terraform"
  | "github"
  | "nginx"
  | "vmware"
  | "react"
  | "nextjs"
  | "typescript"
  | "postgres"
  | "redis"
  | "bash"
  | "cyber";

const BRAND_RULES: { key: BrandKey; pattern: RegExp; color: string }[] = [
  { key: "docker", pattern: /\b(docker|container|containers|dockerfile|compose|حاوية|حاويات|دوكر)\b/i, color: "#2496ed" },
  { key: "kubernetes", pattern: /\b(kubernetes|k8s|kubectl|helm|pod|pods)\b/i, color: "#326ce5" },
  { key: "aws", pattern: /\b(aws|ec2|s3|vpc|rds|lambda|iam|cloudfront|cloudformation|amazon web)\b/i, color: "#ff9900" },
  { key: "terraform", pattern: /\b(terraform|hcl|iac|infrastructure as code)\b/i, color: "#844fba" },
  { key: "linux", pattern: /\b(linux|ubuntu|rhel|redhat|red hat|debian|kernel|systemd|لينكس)\b/i, color: "#f59e0b" },
  { key: "python", pattern: /\b(python|fastapi|django|flask|pip|بايثون)\b/i, color: "#3776ab" },
  { key: "vmware", pattern: /\b(vmware|vsphere|esxi|vcenter|vsan|virtual machine|vms?|hypervisor)\b/i, color: "#607078" },
  { key: "github", pattern: /\b(github|git|ci\/cd|actions|pull request)\b/i, color: "#e2e8f0" },
  { key: "nginx", pattern: /\b(nginx|reverse proxy|load balancer)\b/i, color: "#009639" },
  { key: "react", pattern: /\b(react|front-?end|jsx|tsx)\b/i, color: "#61dafb" },
  { key: "nextjs", pattern: /\b(next\.?js|vercel|turbopack)\b/i, color: "#ffffff" },
  { key: "typescript", pattern: /\b(typescript|javascript|node\.?js|npm)\b/i, color: "#3178c6" },
  { key: "postgres", pattern: /\b(postgres|postgresql|pgvector|sql|database|قواعد البيانات)\b/i, color: "#336791" },
  { key: "redis", pattern: /\b(redis|cache|caching)\b/i, color: "#dc382d" },
  { key: "bash", pattern: /\b(bash|shell|terminal|cli|ssh|curl)\b/i, color: "#4eaa25" },
  { key: "cyber", pattern: /\b(pentest|xss|sqli|owasp|burp|bug bounty|security|cyber|اختراق|أمن سيبراني)\b/i, color: "#f43f5e" },
];

export const detectTechBrand = (text?: string, iconHint?: string): { key: BrandKey; color: string } | null => {
  const hay = `${iconHint || ""} ${text || ""}`.trim();
  if (!hay) return null;
  for (const rule of BRAND_RULES) {
    if (rule.pattern.test(hay)) return { key: rule.key, color: rule.color };
  }
  return null;
};

export const BrandSvg: React.FC<{ brand: BrandKey; size?: number; color?: string }> = ({
  brand,
  size = 34,
  color,
}) => {
  const s = size;
  switch (brand) {
    case "docker": {
      const c = color || "#2496ed";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <rect x="4" y="9" width="3" height="2.6" rx="0.5" fill={c} />
          <rect x="8" y="9" width="3" height="2.6" rx="0.5" fill={c} />
          <rect x="12" y="9" width="3" height="2.6" rx="0.5" fill={c} />
          <rect x="8" y="5.6" width="3" height="2.6" rx="0.5" fill={c} />
          <rect x="12" y="5.6" width="3" height="2.6" rx="0.5" fill={c} />
          <path
            d="M2.5 13h15.5c.8 0 1.8-.3 2.5-1 .4.7.5 1.8 0 2.7-.7 1.3-2 1.8-3.2 2.2-1.9 2.3-4.7 3.1-7.8 3.1-4.6 0-7.5-2.6-7.5-6.2 0-.4.2-.8.5-.8Z"
            fill={c}
          />
          <circle cx="7.2" cy="15.8" r="0.9" fill="#070b14" />
        </svg>
      );
    }
    case "kubernetes": {
      const c = color || "#326ce5";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <polygon points="12,2 20.5,6.2 22,15.2 16,21.5 8,21.5 2,15.2 3.5,6.2" stroke={c} strokeWidth="2" fill={`${c}22`} />
          <circle cx="12" cy="12" r="3.2" stroke={c} strokeWidth="2" />
          <path d="M12 4.5v4.3M12 15.2v4.3M5.5 8.5l3.7 2.1M14.8 13.4l3.7 2.1M18.5 8.5l-3.7 2.1M9.2 13.4l-3.7 2.1" stroke={c} strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      );
    }
    case "aws": {
      const c = color || "#ff9900";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <path d="M6.5 13.2 9 6.5h1.8l2.5 6.7h-1.7l-.5-1.5H8.7l-.5 1.5H6.5Zm2.6-2.8h1.6L9.9 8.1l-.8 2.3Z" fill="#ffffff" />
          <path d="M14.2 6.5h1.6l1.1 4.5 1.1-4.5h1.5l-1.8 6.7h-1.6l-1.9-6.7Z" fill="#ffffff" />
          <path d="M4 16.4c4.5 2.7 10.6 2.8 15.4.3" stroke={c} strokeWidth="2.2" strokeLinecap="round" />
          <path d="M17.4 15.4l2.8.4-.9 2.7" stroke={c} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    }
    case "terraform": {
      const c = color || "#844fba";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <polygon points="3,4 9,7.5 9,14 3,10.5" fill={c} />
          <polygon points="10.2,8 16.2,11.5 16.2,18 10.2,14.5" fill={c} />
          <polygon points="10.2,15.8 16.2,19.3 16.2,23 10.2,19.5" fill={`${c}bb`} />
          <polygon points="17.2,7.5 22,4.7 22,11.2 17.2,14" fill="#a78bfa" />
        </svg>
      );
    }
    case "linux": {
      const c = color || "#f59e0b";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <rect x="3" y="4" width="18" height="16" rx="3" stroke={c} strokeWidth="2" fill={`${c}18`} />
          <path d="M7.5 9.5 10.5 12l-3 2.5M12.5 14.5h4" stroke={c} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    }
    case "python": {
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <path d="M12 3c-3.2 0-4 1.4-4 3v2h4.5v1H7c-2.2 0-3.5 1.4-3.5 3.5S4.8 16 7 16h1.5v-2.2c0-1.8 1.4-3.3 3.3-3.3h4.2c1.4 0 2.5-1.1 2.5-2.5V6c0-1.8-1.4-3-4-3h-2.5Z" fill="#38bdf8" />
          <path d="M12 21c3.2 0 4-1.4 4-3v-2h-4.5v-1H17c2.2 0 3.5-1.4 3.5-3.5S19.2 8 17 8h-1.5v2.2c0 1.8-1.4 3.3-3.3 3.3H8c-1.4 0-2.5 1.1-2.5 2.5V18c0 1.8 1.4 3 4 3H12Z" fill="#fbbf24" />
          <circle cx="9.8" cy="5.8" r="0.9" fill="#070b14" />
          <circle cx="14.2" cy="18.2" r="0.9" fill="#070b14" />
        </svg>
      );
    }
    case "vmware": {
      const c = color || "#38bdf8";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <rect x="3" y="3" width="11" height="11" rx="2.5" stroke={c} strokeWidth="2.2" />
          <rect x="10" y="10" width="11" height="11" rx="2.5" stroke="#fbbf24" strokeWidth="2.2" />
        </svg>
      );
    }
    case "github": {
      const c = color || "#f8fafc";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <circle cx="6.5" cy="6" r="2.2" stroke={c} strokeWidth="2" />
          <circle cx="17.5" cy="8" r="2.2" stroke={c} strokeWidth="2" />
          <circle cx="6.5" cy="18" r="2.2" stroke={c} strokeWidth="2" />
          <path d="M6.5 8.2v7.6M17.5 10.2c0 3.5-2.5 5.3-8.8 5.3" stroke={c} strokeWidth="2" strokeLinecap="round" />
        </svg>
      );
    }
    case "nginx": {
      const c = color || "#22c55e";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <polygon points="12,2.2 20.5,7.1 20.5,16.9 12,21.8 3.5,16.9 3.5,7.1" stroke={c} strokeWidth="2" fill={`${c}20`} />
          <path d="M8.5 16V8l7 8V8" stroke={c} strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    }
    case "react": {
      const c = color || "#61dafb";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <circle cx="12" cy="12" r="2.1" fill={c} />
          <ellipse cx="12" cy="12" rx="9" ry="3.8" stroke={c} strokeWidth="1.6" />
          <ellipse cx="12" cy="12" rx="9" ry="3.8" stroke={c} strokeWidth="1.6" transform="rotate(60 12 12)" />
          <ellipse cx="12" cy="12" rx="9" ry="3.8" stroke={c} strokeWidth="1.6" transform="rotate(120 12 12)" />
        </svg>
      );
    }
    case "nextjs": {
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <circle cx="12" cy="12" r="9.5" stroke="#ffffff" strokeWidth="2" fill="#070b14" />
          <path d="M8.5 16V8l8.5 10.5M15.5 8v5" stroke="#ffffff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    }
    case "typescript": {
      const c = color || "#3178c6";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <rect x="3" y="3" width="18" height="18" rx="3.5" fill={c} />
          <path d="M7.5 10.5h5M10 10.5v7M14.2 16.5c.6.7 1.4 1 2.3 1 1.2 0 2-.6 2-1.5 0-1-.7-1.3-2-1.7-1.1-.3-1.9-.7-1.9-1.6 0-.9.8-1.6 2-1.6.9 0 1.6.3 2 .8" stroke="#ffffff" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      );
    }
    case "postgres": {
      const c = color || "#38bdf8";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <ellipse cx="12" cy="6" rx="7.5" ry="3" stroke={c} strokeWidth="2" fill={`${c}22`} />
          <path d="M4.5 6v12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V6" stroke={c} strokeWidth="2" />
          <path d="M4.5 12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3" stroke={c} strokeWidth="1.8" />
        </svg>
      );
    }
    case "redis": {
      const c = color || "#ef4444";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <polygon points="12,3 21,7.5 12,12 3,7.5" fill={c} />
          <path d="M3 12l9 4.5 9-4.5M3 16.5l9 4.5 9-4.5" stroke={c} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    }
    case "bash": {
      const c = color || "#4ade80";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <rect x="3" y="4" width="18" height="16" rx="3" stroke={c} strokeWidth="2" fill="#0b101b" />
          <path d="M7.5 9.5 11 12l-3.5 2.5M12.5 14.5h4" stroke={c} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    }
    case "cyber":
    default: {
      const c = color || "#f43f5e";
      return (
        <svg width={s} height={s} viewBox="0 0 24 24" fill="none">
          <path d="M12 2.5 4.5 6v5.8c0 4.6 3.2 8.7 7.5 9.7 4.3-1 7.5-5.1 7.5-9.7V6L12 2.5Z" stroke={c} strokeWidth="2" fill={`${c}22`} />
          <path d="M9.5 12l1.8 1.8 3.7-3.8" stroke={c} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    }
  }
};

/** Smart icon resolver: uses real tech brand SVG when detected, else falls back to TechIcon */
export const SmartTechIcon: React.FC<{
  name?: string;
  textHint?: string;
  color: string;
  size?: number;
}> = ({ name, textHint, color, size = 34 }) => {
  const brand = detectTechBrand(textHint, name);
  if (brand) {
    return <BrandSvg brand={brand.key} size={size} />;
  }
  return <TechIcon name={name || "layer"} color={color} size={size} />;
};
