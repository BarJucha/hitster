/**
 * Dismissible notification banner for errors and operational hints.
 */

export interface ErrorBannerProps {
  readonly message: string | null;
  readonly onDismiss: () => void;
}

export function ErrorBanner({ message, onDismiss }: ErrorBannerProps) {
  if (!message) {
    return null;
  }

  return (
    <div className="error-banner" role="alert">
      <span className="error-banner__text">{message}</span>
      <button
        type="button"
        className="error-banner__close"
        onClick={onDismiss}
        aria-label="Zamknij komunikat"
      >
        ✕
      </button>
    </div>
  );
}
