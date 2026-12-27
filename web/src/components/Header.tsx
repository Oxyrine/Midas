import type { ReactNode } from "react";

/** The bar at the top: who this is, where things are, and the controls. The other pages carry the same mark. */
export default function Header({ wide, children }: { wide: boolean; children: ReactNode }) {
  return (
    <header className={wide ? "top green wide" : "top green"}>
      <p className="brand">
        <img src="/favicon.svg" alt="" width="44" height="44" />
        <span>Midas</span>
      </p>
      {wide && (
        <nav className="links" aria-label="Main">
          <a href="#how">How it works</a>
          <a href="#letters">Letters</a>
          <a href="#questions">Questions</a>
        </nav>
      )}
      <div className="tools">{children}</div>
    </header>
  );
}
