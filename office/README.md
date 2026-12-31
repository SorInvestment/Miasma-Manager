# Office preview

An early version of the 3D office from the [spec](../SPEC.md), with three playable quests. The AI agents work in the [engine](../engine/README.md) but are not connected to the office yet, so in these quests you write the code yourself.

It also holds the phase 1 speed test: can one computer draw the office while an AI model is writing?

## Open it

You need Python 3.10 or newer and a browser. Nothing else to install.

From the project's main folder:

```bash
python -m office
```

Your browser opens the office. Press Ctrl+C in the terminal to close it.

## The quests

| Quest | What you do | Checks | Reward |
|---|---|---|---|
| **Quiz game** | Play a game that marks some wrong answers as correct, then find the bug and fix it | 8 | 100 XP |
| **Lunch splitter** | Read an app that splits a bill, predict what it will do, then write the code that stops it losing money | 9 | 150 XP |
| **Room booker** | Read a change someone made to a booking app, prove that it is wrong, explain why in your own words, then fix it | 10 | 200 XP |

You get each job from the Secretary and do it on your office computer. The Reviewer runs the checks on your code. If they all pass, you earn the XP and the project goes on the shelf in your office. Hints are there if you need them. Each quest opens when you finish the one before it.

Nothing is staged:

- **Your code really runs.** The office asks first. The code runs on your computer with your own permissions, not in a sandbox, and is stopped after 10 seconds.
- **Your prediction is compared with a real run.** Only the first guess counts, and a wrong one costs nothing.
- **You prove the change is wrong by running it.** The app books the meeting you typed, and it only counts if the room really ends up booked twice. Nobody grades your explanation, and the app says so.
- **The checks decide.** Steps, XP, and everything the Secretary and Reviewer say come from saved records and test results.
- **You keep the project.** It is saved as a normal folder with a README, and with Git history if Git is installed. The first commits are the code that came with the quest, and the last one is your change.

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

Each quest is a folder in `quests/` with three files: `quest.json` (the words and hints), `start.py` (the code the player gets), and `checks.py` (what the Reviewer tests). `number` in `quest.json` sets the order. An optional `predict` part asks for a prediction before the editor unlocks: `typed` is what gets typed into the starting code, and `find` picks the answer out of what it prints.

An optional `proposal` part shows a change to review instead. It compares `before.py` with `start.py`, and a `proof` function in `checks.py` decides whether what the player typed really breaks it.

The reward on the shelf is drawn in `web/golden.js`, under `trophies`. Each quest needs one with the same name as its folder.

## Tests

```bash
python -m unittest office.test_game office.test_office
node --test office/quest.test.mjs office/speedtest.test.mjs
```

The office works offline. [Three.js](https://threejs.org) (MIT license) and the [Jost](https://github.com/indestructible-type/Jost) font (SIL Open Font License) are included in `web/vendor/`.
