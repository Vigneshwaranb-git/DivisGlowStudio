import type { MetadataRoute } from "next";
import { site } from "@/lib/site";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: site.name,
    short_name: "Divi's Glow",
    description: "Bridal makeup, party makeup, saree draping and saree pleating classes in Salem.",
    start_url: "/",
    display: "standalone",
    background_color: "#1E0B18",
    theme_color: "#1E0B18",
    lang: "en-IN",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
  };
}
