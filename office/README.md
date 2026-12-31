# Office preview

An early version of the 3D office from the [spec](../SPEC.md). You can walk around, meet the team, and use the office computer. The agents are not connected to real work yet.

It also holds the phase 1 speed test: can one computer draw the office while an AI model is writing?

## Open it

You need Python 3.10 or newer and a browser. Nothing else to install.

From the project's main folder:

```bash
python -m office
```

Your browser opens the office. Press Ctrl+C in the terminal to close it.

## Controls

| Key | What it does |
|---|---|
| `W` `A` `S` `D` or arrow keys | Walk (hold `Shift` to run) |
| `V` | Switch between third person and first person |
| Mouse | Drag to look around. In first person, click once to look freely, and press `Esc` to stop |
| `E` | Talk to someone, or use your computer |
| `C` | Open the office computer from anywhere |

If the office feels slow, open the office computer and set the quality to **Light effects**. **Automatic** lowers the quality by itself when it needs to.

## Run the speed test

1. Make sure Ollama is open and the benchmark is **not** running.
2. Plug in the computer and close other programs.
3. Press `C` to open the office computer, pick a model, and choose **Start test**.
4. Keep the window visible until it finishes, then choose **Copy results**.

| Check | Goal |
|---|---|
| Office with no AI running | At least 30 frames per second |
| AI speed with the light office on screen | At most 10% slower than the AI alone |

The test measures the AI alone at the start and again at the end. If those two differ by more than 10%, the result is marked unclear.

The light office draws fewer frames at a lower resolution, skips floor reflections and contact shading, and pauses background movement.

## Tests

```bash
python -m unittest office.test_office
node --test office/speedtest.test.mjs
```

The office works offline. [Three.js](https://threejs.org) (MIT license) and the [Jost](https://github.com/indestructible-type/Jost) font (SIL Open Font License) are included in `web/vendor/`.
