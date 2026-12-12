let audio: HTMLAudioElement | null = null;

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
