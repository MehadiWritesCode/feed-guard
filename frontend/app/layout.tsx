import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "FeedGuard",
  description: "AI-powered social media mental health protection",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`h-full antialiased`} suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}
