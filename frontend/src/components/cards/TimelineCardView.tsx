/**
 * Music card component on a player's timeline (compact vs enlarged, strictly no album covers).
 */

import type { HexColor, TimelineCard } from "@/types/domain";

export interface TimelineCardViewProps {
  readonly card: TimelineCard;
  readonly variant: "compact" | "expanded";
  readonly accentColor: HexColor;
  readonly isNewlyAcquired?: boolean;
}

export function TimelineCardView({
  card,
  variant,
  accentColor,
  isNewlyAcquired = false,
}: TimelineCardViewProps) {
  if (variant === "compact") {
    return (
      <div
        className={[
          "timeline-card",
          "timeline-card--compact",
          isNewlyAcquired ? "timeline-card--fresh" : "",
        ]
          .filter(Boolean)
          .join(" ")}
        style={{ "--card-accent": accentColor } as React.CSSProperties}
      >
        <div className="timeline-card__year">{card.year}</div>
        <div className="timeline-card__short-title">{card.title}</div>

        <div className="timeline-card__tooltip" role="tooltip">
          <div className="timeline-card__tooltip-year">{card.year}</div>
          <div className="timeline-card__tooltip-title">{card.title}</div>
          <div className="timeline-card__tooltip-artist">{card.artist}</div>
        </div>
      </div>
    );
  }

  return (
    <div
      className={[
        "timeline-card",
        "timeline-card--expanded",
        isNewlyAcquired ? "timeline-card--fresh" : "",
      ]
        .filter(Boolean)
        .join(" ")}
      style={{ "--card-accent": accentColor } as React.CSSProperties}
    >
      <div className="timeline-card__year timeline-card__year--lg">{card.year}</div>
      <div className="timeline-card__divider" />
      <div className="timeline-card__title" title={card.title}>
        {card.title}
      </div>
      <div className="timeline-card__artist" title={card.artist}>
        {card.artist}
      </div>
    </div>
  );
}
