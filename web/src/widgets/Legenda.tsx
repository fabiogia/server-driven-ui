import type { CSSProperties } from "react";

export function Legenda({ itens }: { itens: [string, string][] }) {
  if (!itens.length) return null;
  return (
    <div className="legenda">
      {itens.map(([txt, cor]) => (
        <span key={txt} style={{ "--c": cor } as CSSProperties}>{txt}</span>
      ))}
    </div>
  );
}
