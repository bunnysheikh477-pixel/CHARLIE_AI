declare module "siriwave" {
  interface SiriWaveOptions {
    container?: HTMLElement;
    width?: number;
    height?: number;
    style?: string;
    color?: string;
    curveDefinition?: { color: string; supportLine?: boolean }[];
    amplitude?: number;
    speed?: number;
    autostart?: boolean;
  }

  export default class SiriWave {
    constructor(options?: SiriWaveOptions);
    setAmplitude(value: number): void;
    setSpeed(value: number): void;
    start(): void;
    stop(): void;
  }
}
