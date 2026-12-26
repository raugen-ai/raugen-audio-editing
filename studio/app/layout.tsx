import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "raugen-audio-editing",
  description: "Open, edit, and convert audio on this device.",
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html:
              'try{var t=localStorage.getItem("raugen-theme");if(t==="light"){document.documentElement.dataset.theme="light";document.documentElement.style.colorScheme="light"}else{document.documentElement.dataset.theme="dark";document.documentElement.style.colorScheme="dark"}}catch(e){}',
          }}
        />
      </head>
      <body>{children}</body>
    </html>
  );
}
