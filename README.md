# Homegrown

A 3D office where a small team of AI agents helps you build real programs, websites, and simple games. It is made for beginners, and the AI runs on your own computer: no account, no fees, and your code never leaves your machine.

![A sunny 3D office, seen from behind the player, who walks past a large globe toward the team's desks. Labels show that the Builder, the Fixer, and the Manager are idle and the Upgrader needs you. A board on the wall lists the steps of a unit converter.](docs/office.jpg)

*The app with a project its agents built. The Upgrader has finished a step and is waiting for the player's decision.*

## How it works

1. **You describe an idea.** The Manager turns it into a plan and small steps. Nothing is built before you approve them.
2. **The agents build it.** They work one step at a time. Every change is run against real checks, and failed work goes back with the error, up to 3 times.
3. **You decide.** You see the exact change and the test results, and you can try the program yourself. Then you accept the change, or say what is wrong. You can undo what you accepted.

You end up with a normal project with Git history, and it runs without this app. A program is in Python, and a page can be saved as one file that opens with a double-click.

**An agent's words never count as proof.** The list of changes comes from the code itself, and the results come from running it. But sometimes only you can know what is right. If a step changes something that worked before, the app shows you both versions and asks:

![The office computer asks: Is the new way right? It shows the program's screen before and now, side by side, with the different lines marked. The buttons say: The new way is right, Keep the old way, Skip this step.](docs/question.png)

**The office shows what is really happening.** Characters only type while the AI is really working, and three [quests](office/README.md#the-quests) teach you to check code yourself: fix a bug in a quiz game, stop a bill splitter from losing money, and prove that someone's change to a booking app is wrong.

## Results

We tested four small models on a 16 GB laptop with no graphics card. Each one answered 16 beginner coding tasks 5 times, and hidden tests graded every answer.

| Model | First try | With up to 3 fixes |
|---|---|---|
| **`qwen3.5:4b`**, used by the app | 79% | **95%** |
| `nemotron-3.5-bolt:e2b` | 85% | 89% |
| `qwen2.5-coder:7b` | 70% | 80% |
| `granite4:tiny-h` | 64% | 79% |

The last two were tested with fewer practice tests, so their scores with fixes don't compare directly. A typical answer from the app's model took 26 seconds, and no fix broke an answer that was already right. The [full results](benchmark/RESULTS.md) also show where each model fails.

In our own tests, the team has built a tip splitter, a to-do list, an expense tracker, a password checker, a unit converter, and a number guessing game. The expense tracker, which is split across three files, was the hardest. The player had to correct its steps 4 times, give one hint, and report 2 problems.

## Try it

You need [Python 3.10 or newer](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads), and a browser. There are no packages to install.

```bash
git clone https://github.com/SorInvestment/Miasma-Manager.git homegrown
cd homegrown
python -m office
```

If `python` is not found, try `python3`. Your browser opens the office, and the quests work right away.

The AI team also needs [Ollama](https://ollama.com/download) and its model (3.3 GB), which you download once:

```bash
ollama pull qwen3.5:4b
```

The [office guide](office/README.md) explains the controls and how to build something with the team.

## What's inside

| Part | What it does |
|---|---|
| [`office/`](office/README.md) | The 3D office, the office computer, and the quests. Made with [Three.js](https://threejs.org) and Python's standard library. The room's light is worked out ahead of time, to keep it fast on laptops without a graphics card |
| [`engine/`](engine/README.md) | Runs the agents: plans, steps, checks, reports, and undo. It keeps its records in SQLite and every accepted change in Git |
| [`benchmark/`](benchmark/README.md) | 20 beginner tasks and 65 changes to web pages that measure how well local models do |
| [`SPEC.md`](SPEC.md) | What version 1 has to do, and what we learned while building it |

416 Python tests and 36 JavaScript tests cover all of it, and they need no AI.

## Where it stands

This is an early preview.

- **No real beginner has tried it yet.** So we can't say yet how well one gets along with it.
- **Python programs are not in a sandbox.** Code written by the AI runs with your own permissions. The app asks first for each project, and stops code that takes too long. Pages are locked in.
- **It builds small programs for the terminal, and pages that grow out of one of four starting points:** a tracker, a page for your bank file, a small website, and a game with two paddles. A longer wish is built in parts: of one with twelve things, 8 worked. Bigger projects are [planned next](SPEC.md#15-after-the-four-builds-phases-6-to-12).
- **Changes to the four pages often fail.** What each page does from the start is tested. Of 10 changes each, 6 worked for a tracker and 7 for the website, but only 2 each for the bank file and the game. Some were wrong although the app said that they were done. It tells you the numbers before you start.
- **The AI makes mistakes.** Before it builds a program, it writes a sample of the screen for you to read. In our last check, 2 of 10 samples had a wrong line.
- **It has run on Windows and Linux.** Nobody has tried it on a Mac.

## License

[Apache 2.0](LICENSE). Three.js (MIT license) and the [Jost](https://github.com/indestructible-type/Jost) font (SIL Open Font License) are included in `office/web/vendor/`. Chart.js, Tabulator, sql.js with SQLite, and Kontra are included in [`engine/libraries/`](engine/libraries), each with its license (MIT, and public domain for SQLite).
