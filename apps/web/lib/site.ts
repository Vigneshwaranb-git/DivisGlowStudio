// Static brand constants. Business details (address, phone, hours) come from site settings.
export const site = {
  name: "Divi's Glow Studio",
  tagline: "Your day. Your glow. We'll take care of the rest.",
  url: process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000",
  city: "Salem, Tamil Nadu",
};

export const nav = [
  { href: "/bridal", label: "Bridal" },
  { href: "/services", label: "Services" },
  { href: "/classes", label: "Classes" },
  { href: "/gallery", label: "Gallery" },
  { href: "/reviews", label: "Reviews" },
  { href: "/about", label: "About" },
  { href: "/contact", label: "Contact" },
];
