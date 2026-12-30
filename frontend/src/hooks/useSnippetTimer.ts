/**
 * Visual snippet progress timer synchronized with snippet playback start/pause.
 */

import { useCallback, useEffect, useState } from "react";

export interface SnippetTimerState {
  readonly elapsedSeconds: number;
  readonly isTimerRunning: boolean;
  readonly startTimer: () => void;
  readonly stopTimer: () => void;
  readonly resetTimer: () => void;
}

export function useSnippetTimer(durationSeconds: number): SnippetTimerState {
  const [elapsedSeconds, setElapsedSeconds] = useState<number>(0);
  const [isTimerRunning, setIsTimerRunning] = useState<boolean>(false);

  useEffect(() => {
    if (!isTimerRunning) {
      return;
    }

    const startedAt = Date.now();
    const interval = window.setInterval(() => {
      const elapsed = (Date.now() - startedAt) / 1000;
      if (elapsed >= durationSeconds) {
        setElapsedSeconds(durationSeconds);
        setIsTimerRunning(false);
      } else {
        setElapsedSeconds(elapsed);
      }
    }, 100);

    return () => window.clearInterval(interval);
  }, [isTimerRunning, durationSeconds]);

  const startTimer = useCallback(() => {
    setElapsedSeconds(0);
    setIsTimerRunning(true);
  }, []);

  const stopTimer = useCallback(() => {
    setIsTimerRunning(false);
  }, []);

  const resetTimer = useCallback(() => {
    setIsTimerRunning(false);
    setElapsedSeconds(0);
  }, []);

  return {
    elapsedSeconds,
    isTimerRunning,
    startTimer,
    stopTimer,
    resetTimer,
  };
}
