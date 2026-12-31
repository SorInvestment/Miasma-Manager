# Office preview

An early version of the 3D office from the [spec](../SPEC.md), with one playable quest. The AI agents are not connected yet, so in this quest you write the code yourself.

It also holds the phase 1 speed test: can one computer draw the office while an AI model is writing?

## Open it

You need Python 3.10 or newer and a browser. Nothing else to install.

From the project's main folder:

```bash
python -m office
```

Your browser opens the office. Press Ctrl+C in the terminal to close it.

## The first quest

A quiz game marks some wrong answers as correct. You get the job from the Secretary, play the game, find the bug, and fix it on your office computer. The Reviewer runs 8 checks on your code. If they all pass, you earn 100 XP and the game goes on the shelf in your office. Hints are there if you need them.

Nothing is staged:

- **Your code really runs.** The office asks first. The code runs on your computer with your own permissions, not in a sandbox, and is stopped after 10 seconds.
- **The checks decide.** Steps, XP, and everything the Secretary and Reviewer say come from saved records and test results.
- **You keep the project.** It is saved as a normal folder with a README, and with Git history if Git is installed. The first commit is the starting code, and the next one is your fix.

Your progress is in `my_office/progress.db`, and finished projects are in `my_office/projects/`. Git ignores that folder, so your work is never uploaded with this one. To start fresh, close the office and delete `my_office`.

## Controls

| Key | What it does |
|---|---|
| `W` `A` `S` `D` or arrow keys | Walk (hold `Shift` to run) |
| `V` | Switch between third person and first person |
| Mouse | Drag to look around. In first person, click once to look freely, and press `Esc` to stop |
| `E` | Talk to someone, use your computer, or look at your shelf |
| `C` | Open the office computer from anywhere |

If the office feels slow, open **Settings** on the office computer and set the quality to **Light effects**. **Automatic** lowers the quality by itself when it needs to.

## Run the speed test

1. Make sure Ollama is open and the benchmark is **not** running.
2. Plug in the computer and close other programs.
3. Press `C` to open the office computer, choose **Settings**, pick a model, and choose **Start test**.
4. Keep the window visible until it finishes, then choose **Copy results**.

| Check | Goal |
|---|---|
| Office with no AI running | At least 30 frames per second |
| AI speed with the light office on screen | At most 10% slower than the AI alone |

The test measures the AI alone at the start and again at the end. If those two differ by more than 10%, the result is marked unclear.

The light office draws fewer frames at a lower resolution, skips floor reflections and contact shading, and pauses background movement.

## Add a quest

Each quest is a folder in `quests/` with three files: `quest.json` (the words and hints), `start.py` (the code the player gets), and `checks.py` (what the Reviewer tests). The office currently shows only the first one.

## Tests

```bash
python -m unittest office.test_game office.test_office
node --test office/quest.test.mjs office/speedtest.test.mjs
```

The office works offline. [Three.js](https://threejs.org) (MIT license) and the [Jost](https://github.com/indestructible-type/Jost) font (SIL Open Font License) are included in `web/vendor/`.
