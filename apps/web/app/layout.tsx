import "@fontsource-variable/inter";
import "./globals.css";
export const metadata = {
  title: "Relay · Incident intelligence",
  description: "Read-only investigations and human review",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
