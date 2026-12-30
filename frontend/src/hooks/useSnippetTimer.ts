/**
 * Visual snippet progress timer supporting real pause and resume without resetting elapsed time.
 */

import { useCallback, useEffect, useRef, useState } from "react";

export interface SnippetTimerState {
  readonly elapsedSeconds: number;
  readonly remainingSeconds: number;
  readonly isTimerRunning: boolean;
  readonly isPausedMidSnippet: boolean;
  readonly startTimer: () => void;
  readonly pauseTimer: () => void;
  readonly resumeTimer: () => void;
  readonly resetTimer: () => void;
}

export function useSnippetTimer(durationSeconds: number): SnippetTimerState {
  const [elapsedSeconds, setElapsedSeconds] = useState<number>(0);
  const [isTimerRunning, setIsTimerRunning] = useState<boolean>(false);
  const [isPaused, setIsPaused] = useState<boolean>(false);

  const accumulatedRef = useRef<number>(0);
  const startedAtRef = useRef<number>(0);

  useEffect(() => {
    if (!isTimerRunning) {
      return;
    }

    startedAtRef.current = Date.now();
    const interval = window.setInterval(() => {
      const current = accumulatedRef.current + (Date.now() - startedAtRef.current) / 1000;
      if (current >= durationSeconds) {
        accumulatedRef.current = durationSeconds;
        setElapsedSeconds(durationSeconds);
        setIsTimerRunning(false);
        setIsPaused(false);
      } else {
        setElapsedSeconds(current);
      }
    }, 100);

    return () => window.clearInterval(interval);
  }, [isTimerRunning, durationSeconds]);

  const startTimer = useCallback(() => {
    accumulatedRef.current = 0;
    setElapsedSeconds(0);
    setIsPaused(false);
    setIsTimerRunning(true);
  }, []);

  const pauseTimer = useCallback(() => {
    if (isTimerRunning) {
      const current = Math.min(
        durationSeconds,
        accumulatedRef.current + (Date.now() - startedAtRef.current) / 1000,
      );
      accumulatedRef.current = current;
      setElapsedSeconds(current);
      setIsTimerRunning(false);
      setIsPaused(current > 0 && current < durationSeconds - 0.25);
    }
  }, [isTimerRunning, durationSeconds]);

  const resumeTimer = useCallback(() => {
    if (accumulatedRef.current < durationSeconds - 0.25) {
      setIsPaused(false);
      setIsTimerRunning(true);
    }
  }, [durationSeconds]);

  const resetTimer = useCallback(() => {
    accumulatedRef.current = 0;
    setIsTimerRunning(false);
    setIsPaused(false);
    setElapsedSeconds(0);
  }, []);

  const remainingSeconds = Math.max(0, durationSeconds - elapsedSeconds);
  const isPausedMidSnippet = isPaused && remainingSeconds > 0.25;

  return {
    elapsedSeconds,
    remainingSeconds,
    isTimerRunning,
    isPausedMidSnippet,
    startTimer,
    pauseTimer,
    resumeTimer,
    resetTimer,
  };
}
