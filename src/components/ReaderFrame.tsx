import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";

const github = "https://github.com/hypertrial/travelcanary";
type Edition = { edition?: string };
function editionQuery(edition?: string) {
  return edition ? "?edition=" + encodeURIComponent(edition) : "";
}

export function Masthead({ edition, home }: Edition & { home?: boolean }) {
  const pin = editionQuery(edition);
  return (
    <header className="mast">
      <Link href={home ? "/" : "/" + pin} prefetch={false} className="wordmark">
        <Image
          priority
          src="/brand/logo-icon.png"
          width={38}
          height={38}
          alt=""
        />
        <span>
          TravelCanary<small>by Hypertrial</small>
        </span>
      </Link>
      <nav aria-label="Main Navigation">
        <a href={"/about" + pin}>About</a>
        <a href={github}>
          GitHub <span aria-hidden="true">↗</span>
        </a>
      </nav>
    </header>
  );
}

export function ReaderFooter({ edition }: Edition) {
  const pin = editionQuery(edition);
  return (
    <footer>
      <nav aria-label="Footer">
        <a href={"/methodology" + pin}>Methodology</a>
        <a href={"/coverage" + pin}>Evidence and Revisions</a>
        <a href={github}>GitHub</a>
        <a href={"/privacy" + pin}>Privacy</a>
      </nav>
      <a href="https://www.hypertrial.ai/">TravelCanary by Hypertrial</a>
    </footer>
  );
}

export function ReaderFrame({
  edition,
  children,
  story = false,
}: Edition & { children: ReactNode; story?: boolean }) {
  return (
    <main className={story ? "shell story-shell" : "shell info-shell"}>
      <Masthead edition={edition} />
      {children}
      <ReaderFooter edition={edition} />
    </main>
  );
}
