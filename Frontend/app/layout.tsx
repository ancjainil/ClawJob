import './globals.css';
import React from 'react';

export const metadata = {
  title: 'JobSearch Tracker',
  description: 'Sleek job tracking UI'
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
