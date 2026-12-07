// Speaking feedback computed on the phone from your transcript.
const FILLERS = ["um", "uh", "erm", "like", "basically", "actually", "literally", "you know", "i mean", "sort of", "kind of"];

export function countWords(text) {
  return (text.match(/\b[\w'’-]+\b/g) || []).length;
}

// "like" is only a filler when it is not doing real work ("I would like to", "something like that").
const NOT_FILLER_BEFORE = new Set(["would", "i'd", "we'd", "you'd", "they'd", "i", "we", "you", "they", "people", "don't", "didn't", "do", "did", "something", "anything", "nothing", "looks", "feels", "sounds", "seems", "look", "feel"]);
const NOT_FILLER_AFTER = new Set(["to", "a", "an", "the", "this", "that", "it", "them", "you", "us", "me", "my", "your", "our", "their", "how", "what", "when", "his", "her", "him"]);

export function countFillers(text) {
  const words = text.toLowerCase().replace(/[^\w'’\s-]/g, " ").replace(/\s+/g, " ").trim().split(" ").filter(Boolean);
  const byWord = {};
  let total = 0;
  const bump = (f) => { byWord[f] = (byWord[f] || 0) + 1; total += 1; };
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    if (w === "like") {
      if (!NOT_FILLER_BEFORE.has(words[i - 1] || "") && !NOT_FILLER_AFTER.has(words[i + 1] || "")) bump("like");
      continue;
    }
    for (const f of FILLERS) {
      if (f === "like") continue;
      const parts = f.split(" ");
      if (parts.every((p, k) => words[i + k] === p)) {
        bump(f);
        i += parts.length - 1;
        break;
      }
    }
  }
  return { total, byWord };
}

export function wordsPerMinute(words, seconds) {
  if (seconds < 3) return null;
  return Math.round((words / seconds) * 60);
}

export function speakingTips({ words, seconds }, text) {
  const tips = [];
  const wpm = wordsPerMinute(words, seconds);
  if (words < 40) tips.push("Your answer was very short. Aim for 100 to 160 words, about a minute.");
  else if (words > 230) tips.push("That ran long. Lead with the answer, then give two or three points.");
  if (wpm !== null && wpm > 175) tips.push(`You spoke fast (${wpm} words a minute). Slow down a little.`);
  if (wpm !== null && wpm < 100 && words >= 40) tips.push(`Your pace was slow (${wpm} words a minute). Keep it flowing.`);
  const fillers = countFillers(text);
  if (fillers.total >= 4) {
    const top = Object.entries(fillers.byWord).sort((a, b) => b[1] - a[1])[0];
    tips.push(`You used filler words ${fillers.total} times, most often "${top[0]}". Pause instead.`);
  }
  if (!/\b(i|my|we|our)\b/i.test(text) && words >= 40) tips.push("Use first person: say what you did, not just what is generally true.");
  return tips;
}

export function formatClock(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
