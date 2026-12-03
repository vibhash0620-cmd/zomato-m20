import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "BiteMind · Find your next meal with AI",
  description:
    "AI concierge for Bangalore restaurants — filter by taste, then rank and explain with LLM.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen font-sans antialiased" suppressHydrationWarning>
        {children}
      </body>
    </html>
  );
}
