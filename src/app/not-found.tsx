import Link from "next/link";
import { ReaderFrame } from "@/components/ReaderFrame";

export default function NotFound() {
  return (
    <ReaderFrame>
      <section className="hero-v2">
        <p className="eyebrow">404</p>
        <h1>Page Not Found</h1>
        <Link href="/">View the Current Edition</Link>
      </section>
    </ReaderFrame>
  );
}
