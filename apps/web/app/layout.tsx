import type { Metadata, Viewport } from "next";
import { Cormorant_Garamond, Manrope, Noto_Sans_Tamil } from "next/font/google";
import "./globals.css";
import { AnnouncementBar } from "@/components/announcement-bar";
import { Header } from "@/components/header";
import { Footer } from "@/components/footer";
import { FloatingActions } from "@/components/floating-actions";
import { Analytics } from "@/components/analytics";
import { ConsentBanner } from "@/components/consent-banner";
import { ScrollUI } from "@/components/scroll-ui";
import { SiteChrome } from "@/components/site-chrome";
import { TopBar } from "@/components/top-bar";
import { getLocations, getSettingsSafe } from "@/lib/api";
import { site } from "@/lib/site";

const cormorant = Cormorant_Garamond({
  subsets: ["latin"],
  weight: ["600", "700"],
  variable: "--font-cormorant",
  display: "swap",
});
const manrope = Manrope({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-manrope",
  display: "swap",
});
const notoTamil = Noto_Sans_Tamil({
  subsets: ["tamil"],
  weight: ["400", "500", "600"],
  variable: "--font-noto-tamil",
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL(site.url),
  title: { default: `Bridal Makeup Artist in Salem | ${site.name}`, template: `%s | ${site.name}` },
  description:
    "Bridal makeup, party makeup, saree draping and saree pleating classes in Salem, Tamil Nadu.",
  openGraph: { siteName: site.name, locale: "en_IN", type: "website" },
  twitter: { card: "summary_large_image" },
};

export const viewport: Viewport = { themeColor: "#4A1C3B" };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const settings = await getSettingsSafe();
  const areas = await getLocations();
  return (
    <html lang="en-IN" className={`${cormorant.variable} ${manrope.variable} ${notoTamil.variable}`}>
      <body className="md:pb-0">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-plum focus:px-4 focus:py-2 focus:text-ivory"
        >
          Skip to content
        </a>
        <SiteChrome
          banner={
            <>
              <ScrollUI />
              <Analytics />
              <TopBar settings={settings} />
              <AnnouncementBar settings={settings} />
            </>
          }
          header={<Header />}
          footer={<Footer settings={settings} areas={areas} />}
          actions={
            <>
              <FloatingActions settings={settings} />
              <ConsentBanner />
            </>
          }
        >
          {children}
        </SiteChrome>
      </body>
    </html>
  );
}
