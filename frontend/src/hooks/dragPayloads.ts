/**
 * Drag-and-drop payload helpers for mouse dragging of the mystery card and player tokens.
 */

import type { PlayerId } from "@/types/domain";

export const DRAG_MIME_TYPE = "application/x-hitster-drag";

export type DragPayload =
  | { readonly kind: "mystery_card" }
  | { readonly kind: "challenge_token"; readonly playerId: PlayerId };

export function encodeDragPayload(payload: DragPayload): string {
  return JSON.stringify(payload);
}

export function decodeDragPayload(raw: string): DragPayload | null {
  if (!raw) {
    return null;
  }
  try {
    const parsed = JSON.parse(raw) as Partial<DragPayload>;
    if (parsed.kind === "mystery_card") {
      return { kind: "mystery_card" };
    }
    if (parsed.kind === "challenge_token" && typeof parsed.playerId === "string") {
      return { kind: "challenge_token", playerId: parsed.playerId };
    }
    return null;
  } catch {
    return null;
  }
}
