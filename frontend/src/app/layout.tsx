import type { Metadata } from "next";
import "./globals.css";
import "./stitch.css";
import { Providers } from "@/components/providers";
import { Shell } from "@/components/shell";
export const metadata: Metadata = {
  title: {
    default: "AeroSense AI — Environmental Intelligence",
    template: "%s | AeroSense AI",
  },
  description:
    "India-first air quality intelligence. Real environmental data, transparent sources and responsible research predictions.",
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      data-theme="dark"
      data-scroll-behavior="smooth"
      suppressHydrationWarning
    >
      <body>
        <Providers>
          <Shell>{children}</Shell>
        </Providers>
      </body>
    </html>
  );
}
