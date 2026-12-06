/**
 * Frontend example: count rest from the exact moment a set is completed.
 * This includes upload, Role-1 video analysis, Role-2 analysis and response time.
 */

// Call this at the moment the user finishes a set, before upload/analysis.
export function markSetFinished() {
  return performance.now();
}

// Call after receiving the analyze_set API response.
export function getRemainingRestSeconds(setFinishedAt, result) {
  if (!result || result.rest_sec == null) {
    return null; // Recommendation was withheld.
  }

  const elapsedSec = (performance.now() - setFinishedAt) / 1000;
  return Math.max(0, Math.ceil(Number(result.rest_sec) - elapsedSec));
}

// Example usage:
// const setFinishedAt = markSetFinished();
// const result = await analyzeSetApi(payload);
// const remaining = getRemainingRestSeconds(setFinishedAt, result);
// if (remaining === null) showRestRecommendationUnavailable();
// else startRestTimer(remaining);
