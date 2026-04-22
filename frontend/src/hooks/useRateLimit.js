import { useState, useCallback, useRef } from 'react';

const MAX_PER_MINUTE = 20; // mirrors backend RATE_LIMIT_PER_MINUTE

export default function useRateLimit() {
  const [rateLimited, setRateLimited]     = useState(false);
  const [countdown, setCountdown]         = useState(0);
  const [queriesUsed, setQueriesUsed]     = useState(0);
  const countdownRef = useRef(null);

  const startCountdown = useCallback((seconds = 60) => {
    if (countdownRef.current) clearInterval(countdownRef.current);
    setCountdown(seconds);
    countdownRef.current = setInterval(() => {
      setCountdown(prev => {
        if (prev <= 1) {
          clearInterval(countdownRef.current);
          setRateLimited(false);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
  }, []);

  // Call this when a 429 arrives
  const onRateLimited = useCallback((retryAfter = 60) => {
    setRateLimited(true);
    startCountdown(retryAfter);
  }, [startCountdown]);

  // Call this after each successful query to track usage
  const onQuerySuccess = useCallback(() => {
    setQueriesUsed(prev => prev + 1);
  }, []);

  const remaining = Math.max(0, MAX_PER_MINUTE - queriesUsed);
  const usagePercent = Math.min(100, (queriesUsed / MAX_PER_MINUTE) * 100);

  return {
    rateLimited,
    countdown,
    queriesUsed,
    remaining,
    usagePercent,
    onRateLimited,
    onQuerySuccess,
    MAX_PER_MINUTE,
  };
}
