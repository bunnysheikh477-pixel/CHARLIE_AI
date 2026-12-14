let audio: HTMLAudioElement | null = null;
let currentUtterance: SpeechSynthesisUtterance | null = null;
let currentOnEnd: (() => void) | null = null;
let speechRequest = 0;

export interface SpeakHandlers {
  onStart?: () => void;
  onEnd?: () => void;
}

export type VoicePersona = "Vision" | "Wanda";

/** Play the assistant start-up sound in the browser. */
export function playAssistantSound(): void {
  if (typeof window === "undefined") return;
  try {
    audio = audio ?? new Audio("/start_sound.mp3");
    audio.currentTime = 0;
    void audio.play().catch(() => {
      // Autoplay can be blocked until the user interacts with the page.
    });
  } catch {
    // Audio is a nice-to-have; never break the UI.
  }
}

/** Stop the start-up sound as well as any speech. */
export function stopAssistantAudio(): void {
  if (typeof window === "undefined") return;
  try {
    if (audio) {
      audio.pause();
      audio.currentTime = 0;
    }
  } catch {
    // Ignore unsupported audio elements.
  }
  stopSpeaking();
}

const MALE_VOICE_HINTS =
  /david|mark|george|james|daniel|alex|fred|ryan|guy|andrew|brian|christopher|eric|male|google uk english male|microsoft (david|mark|guy|ryan|andrew|brian)/i;

const FEMALE_VOICE_HINTS =
  /zira|aria|jenny|samantha|susan|hazel|female|eva|sabina|helena|emma|ava|allison|serena|karen|moira|tessa|victoria|google us english/i;

function pickVoice(
  voices: SpeechSynthesisVoice[],
  persona: VoicePersona,
): SpeechSynthesisVoice | undefined {
  const english = voices.filter((voice) => /^en[-_]/i.test(voice.lang));
  const pool = english.length > 0 ? english : voices;
  const isFemale = (voice: SpeechSynthesisVoice) =>
    FEMALE_VOICE_HINTS.test(voice.name);
  const isMale = (voice: SpeechSynthesisVoice) =>
    MALE_VOICE_HINTS.test(voice.name);

  const preferred = pool.filter((voice) =>
    persona === "Wanda" ? isFemale(voice) : isMale(voice),
  );
  const opposite = pool.filter((voice) =>
    persona === "Wanda" ? isMale(voice) : isFemale(voice),
  );
  const neutral = pool.filter(
    (voice) => !isFemale(voice) && !isMale(voice),
  );

  return (
    preferred.find((voice) => /natural|neural|online/i.test(voice.name)) ||
    preferred[0] ||
    neutral.find((voice) => /natural|neural/i.test(voice.name)) ||
    neutral.find((voice) => voice.localService) ||
    neutral[0] ||
    opposite[0] ||
    pool[0]
  );
}

/**
 * Resolve a voice exactly once.
 *
 * The first time the page loads, browsers often return an empty voice list.
 * Waiting for ``voiceschanged`` (with a short fallback) prevents the first
 * utterance from being queued once with the system default voice and again
 * with the preferred voice, which sounded like two people talking.
 */
function resolveVoice(
  synth: SpeechSynthesis,
  persona: VoicePersona,
  onReady: (voice: SpeechSynthesisVoice | undefined) => void,
): void {
  let settled = false;
  const finish = (voice: SpeechSynthesisVoice | undefined) => {
    if (settled) return;
    settled = true;
    onReady(voice);
  };

  const existing = synth.getVoices();
  if (existing.length > 0) {
    finish(pickVoice(existing, persona));
    return;
  }

  const onChange = () => {
    const voices = synth.getVoices();
    if (voices.length > 0) {
      synth.removeEventListener("voiceschanged", onChange);
      finish(pickVoice(voices, persona));
    }
  };

  synth.addEventListener("voiceschanged", onChange);
  window.setTimeout(() => {
    synth.removeEventListener("voiceschanged", onChange);
    finish(pickVoice(synth.getVoices(), persona));
  }, 500);
}

/**
 * Speak assistant text with the browser's speech synthesis.
 *
 * Every call cancels the previous utterance first so replies never overlap.
 * A request counter prevents a delayed voice lookup from speaking after a
 * newer reply (or a stop command) has taken over.
 */
export function speakText(
  text: string,
  handlers: SpeakHandlers = {},
  persona: VoicePersona = "Vision",
): void {
  if (typeof window === "undefined") return;
  const clean = (text || "").replace(/\s+/g, " ").trim();
  if (!clean) return;

  const synth = window.speechSynthesis;
  if (!synth || typeof SpeechSynthesisUtterance === "undefined") return;

  try {
    const request = ++speechRequest;
    synth.cancel();
    synth.resume();
    currentUtterance = null;
    currentOnEnd = null;

    const utterance = new SpeechSynthesisUtterance(clean);
    utterance.rate = 1;
    utterance.pitch = persona === "Wanda" ? 1.08 : 0.95;
    utterance.volume = 1;
    utterance.lang = "en-US";

    resolveVoice(synth, persona, (voice) => {
      if (request !== speechRequest) return;

      if (voice) utterance.voice = voice;
      currentUtterance = utterance;
      currentOnEnd = handlers.onEnd ?? null;

      const finish = () => {
        if (currentUtterance === utterance) {
          currentUtterance = null;
          currentOnEnd = null;
        }
        handlers.onEnd?.();
      };
      utterance.onend = finish;
      utterance.onerror = finish;
      handlers.onStart?.();
      synth.speak(utterance);
    });
  } catch {
    // Speech is a nice-to-have; never break the UI.
    handlers.onEnd?.();
  }
}

/** Stop any speech that is currently playing. */
export function stopSpeaking(): void {
  if (typeof window === "undefined") return;
  try {
    speechRequest += 1;
    window.speechSynthesis?.cancel();
    currentUtterance = null;
    const onEnd = currentOnEnd;
    currentOnEnd = null;
    onEnd?.();
  } catch {
    // Ignore browsers without speech synthesis.
  }
}

/** True while the browser is speaking an assistant reply. */
export function isSpeaking(): boolean {
  if (typeof window === "undefined") return false;
  try {
    return Boolean(window.speechSynthesis?.speaking);
  } catch {
    return false;
  }
}
