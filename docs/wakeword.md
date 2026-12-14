# Wake Word: "Wanda, wake up!"

## Important: exact phrase support

The exact phrase **"Wanda, wake up!"** is **not** included as a stock/pretrained openWakeWord model.
This project **does not silently substitute** another phrase.

To make wake-word detection work, you must provide a custom openWakeWord model trained for the phrase
`Wanda, wake up` and place it at:

```
backend/models/vision_wake_up.onnx
```

(or set `VISIONQUEST_WAKEWORD_MODEL` to the model path).

The detector loads only the configured custom model path(s). If the model is missing, the service reports
an explicit error and keeps the app running (manual mic button still works).

## Recommended: train a custom openWakeWord model (Google Colab)

openWakeWord provides an official training notebook that generates synthetic training data and trains a
model for a custom phrase.

1. Open the official openWakeWord training notebook:
   - https://github.com/dscripka/openWakeWord/blob/main/notebooks/automatic_model_training.ipynb
   - Or the Colab link from the openWakeWord README.

2. In the notebook, set the target phrase to:
   - `vision wake up`

3. Generate synthetic samples (the notebook uses TTS voices) and train the model.
   - Recommended: include variations like "vision wake up", "vision, wake up".
   - Use negative examples / background noise as the notebook suggests to reduce false positives.

4. Export/download the trained model as ONNX (preferred on Windows):
   - `vision_wake_up.onnx`

5. Copy the model into this project:
   - `E:\Personal Working\Projects\VISIONQUEST\backend\models\vision_wake_up.onnx`

6. Install wake-word dependencies:
   ```powershell
   pip install -r backend/requirements-wakeword.txt
   ```

7. Run Wanda:
   ```powershell
   python -m backend.run
   ```

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `VISIONQUEST_WAKEWORD_MODEL` | `backend/models/vision_wake_up.onnx` | Path to custom openWakeWord model (.onnx/.tflite). Multiple paths can be separated by `;` on Windows. |
| `VISIONQUEST_WAKEWORD_THRESHOLD` | `0.5` | Detection threshold (0-1). Lower = more sensitive, higher = fewer false positives. |
| `VISIONQUEST_WAKEWORD_VAD` | `1` | Enable Silero VAD gate (`1`/`0`). VAD reduces false triggers on silence/noise. |
| `VISIONQUEST_WAKEWORD_FRAMEWORK` | `onnx` | Inference framework: `onnx` (recommended) or `tflite`. |
| `VISIONQUEST_WAKEWORD_DEVICE` | (default input device) | Optional sounddevice input device index/name. |
| `VISIONQUEST_WAKEWORD_LOCK_PORT` | `52891` | Localhost port used for single-instance lock. |
| `VISIONQUEST_MODE` | (empty) | Set to `wakeword` to run standalone wake-word-only process. |

## How it works (local, private)

- Audio is captured locally from the microphone using `sounddevice` at 16 kHz mono.
- Frames are passed to openWakeWord locally (ONNX/TFLite runtime). No audio is uploaded.
- Audio frames are processed in memory and discarded; no recordings are saved.
- Optional Silero VAD is used locally to ignore non-speech frames.
- When the wake phrase is detected, Wanda switches to ACTIVATING/LISTENING and uses the existing
  STT/TTS pipeline for the command.

## Model placement

```
VISIONQUEST/
  backend/
    models/
      vision_wake_up.onnx    # your trained custom model (required for "Wanda, wake up!")
      README.md
```

## Troubleshooting

- **"No wake-word model configured / model file not found"**: train and place the custom model, or set `VISIONQUEST_WAKEWORD_MODEL`.
- **Mic error / device unavailable**: check Windows microphone permissions and default input device. The service retries automatically.
- **False positives**: increase `VISIONQUEST_WAKEWORD_THRESHOLD` (e.g. `0.65`) and retrain with more negative examples.
- **Missed detections**: lower threshold slightly (e.g. `0.4`), speak clearly, and ensure the model was trained on "vision wake up".
- **Duplicate instances**: `backend/run.py` uses a localhost lock port; only one instance should run.
