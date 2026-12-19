import type { Metadata } from "next";
import { Suspense } from "react";
import "./globals.css";
import { Navbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "Andaaz Se — Traditional Cooking Videos to Structured Recipes",
  description:
    "Convert traditional home-cooking videos in Hindi or Hinglish into beginner-friendly, timestamped recipes while preserving sensory cues.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col antialiased bg-[#FDF8F2] text-[#3B2314]">
        <Suspense fallback={null}>
          <Navbar />
        </Suspense>
        <main className="flex-1">{children}</main>
        <footer className="border-t border-[#E8D9C5] bg-[#F6EDE1]/60 py-6 mt-16">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-3 text-sm text-[#6E4E37]">
            <p>
              <span className="font-semibold text-[#3B2314]">Andaaz Se</span>{" "}
              — Preserving traditional kitchen wisdom.
            </p>
            <p>Amazon Winter Hackathon • Frontend Foundation</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
