import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Planes of Existence Viewer",
  description:
    "A standalone React Three Fiber viewer for the Planes of Existence Blender interpretation."
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
