// Business details are [TBD] until confirmed by the studio owner. Never ship placeholders.
export const site = {
  name: "Divi's Glow Studio",
  tagline: "Your day. Your glow. We'll take care of the rest.",
  url: process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000",
  whatsapp: process.env.NEXT_PUBLIC_WHATSAPP_NUMBER ?? "",
  city: "Salem, Tamil Nadu",
};

export function whatsappLink(message: string): string | null {
  if (!site.whatsapp) return null;
  return `https://wa.me/${site.whatsapp.replace(/\D/g, "")}?text=${encodeURIComponent(message)}`;
}

export const nav = [
  { href: "/bridal", label: "Bridal" },
  { href: "/services", label: "Services" },
  { href: "/classes", label: "Classes" },
  { href: "/gallery", label: "Gallery" },
  { href: "/reviews", label: "Reviews" },
  { href: "/about", label: "About" },
  { href: "/contact", label: "Contact" },
];
