# Office preview

An early version of the 3D office from the [spec](../SPEC.md). An AI team that runs on your own computer builds small Python programs, trackers, websites, and simple games with you, and three quests teach you to check code yourself.

It also holds the phase 1 speed test: can one computer draw the office while an AI model is writing?

## Open it

You need Python 3.10 or newer and a browser. From the project's main folder:

```bash
python -m office
```

Your browser opens the office. Press Ctrl+C in the terminal to close it.

The quests work right away. The AI team also needs Git, [Ollama](https://ollama.com), and its model (3.3 GB), which you download once:

```bash
ollama pull qwen3.5:4b
```

## Build something with your AI team

Tell the Manager your idea, or open **Build** on the office computer. Small programs that ask questions and show answers in a terminal window work best. Pages grow out of one of four starting points: a tracker, a page for your bank file, a small website, and a game with two paddles. Changes to them often fail, and the office tells you how often before you start. Bigger ones, and programs with their own windows, are not possible yet.

1. **Read the plan.** Approve it, or say what to change. It also says what the project starts from: a program in the terminal, or a page that works already. You can switch.
2. **Read the steps.** Each one shows the checks, or a sample of the screen, that decide whether it is done. The AI worked them out and can be wrong, so look for mistakes. You can correct them yourself, ask the Manager to change a step, or leave a step out. For a page, you pick the kind of check from a list.
3. **Allow the project to run code.** You are asked once for each project. A Python program runs with your own permissions, not in a sandbox, and is stopped if it takes too long. A page is locked in: it can't reach your files, the internet, or the office.
4. **Read along, or walk away.** One agent works at a time, and you can stop it. The work goes on if you close the page, as long as the terminal window stays open. For a page, choose **Work without me** if you leave for longer: the team then does up to 10 steps without waiting for you. A step takes about 1 to 7 minutes, and your project only changes once you accept something. Plug the laptop in, and leave it open.
5. **Decide.** You see what the checks found, then the exact change, then what the agent says about it. Try the program before you accept anything. If it is different every time, such as a dice game, the check only proves that it runs without an error, so whether it is right is up to you. If a step changes something from an earlier one, you see both side by side and say which way is right. If something is wrong, say so. The Manager turns it into a check that has to fail first, so the fix can be proven. You can also write that check yourself.

**A project with a page** opens right inside the office computer, and keeps what you enter. If something is wrong, do it again on the page, write down what it should show instead, and choose **That's wrong**. What you did becomes a check without any AI, and a fix only counts if it passes. **Save as one file** makes a page that opens with a double-click and no longer needs this app. It is no longer locked in then. [How pages are checked](../engine/README.md#projects-with-a-page)

What you see in the office is real:

- **Nobody pretends to work.** Characters only type while the engine says they are working, and the text on the screen is what the model is writing at that moment.
- **The team takes turns.** The Manager, Builder, Fixer, and Upgrader share one AI model. The Reviewer and the Secretary are plain code, not AI.
- **The AI goes first.** While someone works, the office draws less. While the office computer is open, it draws nothing at all.
- **Every word is on record.** Choose someone under **Team** to read all of their work, including the answers that failed.

Projects are normal folders in `my_office/builds/`, with Git history. They run without this app. How the team works is explained in the [engine's guide](../engine/README.md), which also has a version for the terminal. Both use the same projects, so only one can be open at a time.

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

Your progress is in `my_office/progress.db`, and finished quests are in `my_office/projects/`. Git ignores `my_office`, so your work is never uploaded with this project. To start fresh, close the office and delete `my_office`. That also deletes everything you built with the AI team.

## Controls

| Key | What it does |
|---|---|
| `W` `A` `S` `D`, or `↑` `↓` | Walk (hold `Shift` to run) |
| `←` `→` | Turn |
| Mouse | Click once, then move it to look around. Press `Esc` to get the mouse back. Holding the button and dragging works too |
| Touchscreen | Drag to look around, and tap the floor to walk there |
| `V` | Switch between third person and first person |
| `E` | Talk to someone, use your computer, or look at your shelf |
| `C` | Open the office computer from anywhere |

**Automatic** quality aims for 60 frames per second: it lowers the sharpness first, then the effects, and raises them again when there is time to spare. **Settings** on the office computer shows the current speed. If the office still feels slow, choose **Light effects** there.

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

The light office draws fewer frames at a lower resolution, skips the floor reflections, and pauses background movement.

## Add a quest

Each quest is a folder in `quests/` with three files: `quest.json` (the words and hints), `start.py` (the code the player gets), and `checks.py` (what the Reviewer tests). `number` in `quest.json` sets the order. An optional `predict` part asks for a prediction before the editor unlocks: `typed` is what gets typed into the starting code, and `find` picks the answer out of what it prints.

An optional `proposal` part shows a change to review instead. It compares `before.py` with `start.py`, and a `proof` function in `checks.py` decides whether what the player typed really breaks it.

The reward on the shelf is drawn in `web/golden.js`, under `trophies`. Each quest needs one with the same name as its folder.

## Change how the office looks

The furniture is in `web/golden.js`, and its shapes come from `web/kit.js`. Everything that would be slow to work out in every frame is worked out once and saved, by three programs in `bake/`. They need Node.js 22, and two of them also need Python with Pillow:

| Program | What it makes | Run it after |
|---|---|---|
| `node office/bake/room.mjs` | The soft light in the room: from the sky, the lamps, and every wall that passes it on | You move furniture, or change its size or color |
| `node office/bake/view.mjs` | The terrace, the river, the town, and the mountains outside the windows | You change the files that describe the view |
| `node office/bake/materials.mjs` | Wood, concrete, stone, plaster, and fabric | You change the patterns in that file |

The first two take 5 to 10 minutes. Add `--quick` for a rough version in under a minute. A test fails when the furniture and its saved light no longer match.

## Tests

```bash
python -m unittest office.test_game office.test_office office.test_team
node --test office/bake.test.mjs office/quality.test.mjs office/quest.test.mjs office/speedtest.test.mjs office/team.test.mjs
```

The office works offline. [Three.js](https://threejs.org) (MIT license) and the [Jost](https://github.com/indestructible-type/Jost) font (SIL Open Font License) are included in `web/vendor/`.
