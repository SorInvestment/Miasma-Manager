# Engine

The part of the [spec](../SPEC.md) that lets AI agents on your own computer build a small Python project with you. It has no screens of its own. The [3D office](../office/README.md) shows what it does, and a simple terminal script can drive it too.

## Try it

You need Python 3.10 or newer, Git, and [Ollama](https://ollama.com). Download the model once:

```bash
ollama pull qwen3.5:4b
```

Then, from the project's main folder:

```bash
python -m engine
```

Close it whenever you like. Your work is saved, and the same command continues it. Projects are normal folders in `my_office/builds/`. The office uses the same ones, so close it first.

## Can your computer check web pages?

Projects with a page of their own come [next](../SPEC.md#14-the-next-four-builds). Their checks use the browser that is already installed, without a window. This shows whether that works on your computer, and if not, why:

```bash
python -m engine.try_browser
```

It needs no AI, and nothing leaves your computer. If a browser without a window doesn't work, it tries the same in your normal one.

## What happens

1. **You describe an idea.** The Manager writes a plan with a goal, features, and checks for "done". Say what to change until you like it. Nothing is built before you approve it.
2. **The Manager splits it into steps.** Each step has an agent, a goal, and checks with exact answers. The step that makes the program comes with a sample of the screen, showing one full use from opening it to closing it. The engine types what the sample types, and the real program has to print the same lines. Later changes start from what the program really shows, not from a new sample. Read the checks and the sample, because the AI worked them out and it can be wrong. You can change one step by its number, or leave it out, without redoing the others. In the office, you can also type the right sample or checks yourself.
3. **One agent works at a time**, on a separate copy. The Builder starts new files, the Upgrader adds to them, and the Fixer repairs them.
4. **The checks run for real.** They run in order, so one can save something for the next one to load. If one fails, the agent gets the real error, or what the screen really showed, and up to 3 more tries.
5. **You decide.** You see the exact change and the test results first, and the agent's own words last. Accept it, reject it, or say what is wrong. A problem you find becomes a new check, which has to fail before the agent starts fixing it.
6. **You can undo.** Every accepted change is a Git checkpoint. Undo takes the last one back out and keeps your own edits.

**Programs that are different every time**, such as a dice game, work differently, because nobody can know what they will print. The whole program is built in one step. Its sample is only an example, and the check is that it runs without an error. You see what the real program showed, with the computer's picks in parentheses, and decide whether it is right. Later changes start from that screen and are checked line by line again. Checks always get the same luck, so their results never change, and they skip any waiting, so a timer doesn't slow them down.

**A step can change something that worked before.** That can be on purpose, such as a new menu option 3 where the program used to say "3 is not an option." It can also be a mistake, and only you know which. So if a step passes its own checks, but a check from an earlier step now gets another result, you are asked right away. You see the screen before and after. Say that the new way is right, and the old checks stop counting until you undo the step. Keep the old way, and the agent starts over, with the old checks on its list. If something is still different after that, you are asked again. Until you decide, the agent isn't told, so an old check can't mislead it. An error or an endless loop is never on purpose, so the agent has to fix those without asking.

If an agent is still stuck after 3 fixes, it stops, keeps its best version, and shows what failed. It also points out checks that failed every time, because the check may be the mistake. You can split the task into smaller ones, remove a check that is wrong or out of date, or leave the task out.

## What it promises

- **The agent's words never count as proof.** The list of changes comes from the code itself, and results come from running the checks. If an agent says it changed something that it didn't, you get a warning.
- **"Done" means tested.** A change without checks says "Not tested", even after you accept it.
- **Nothing leaves your computer.** The engine only talks to Ollama at `127.0.0.1`, and ignores any proxy settings.
- **Nothing disappears by accident.** Small models often send back only the part they worked on. The engine keeps the rest of the file and tells you what the agent left out.
- **Agents only touch their own project.** They can only name plain Python files, and links to other places are refused.
- **It is not a sandbox.** After you allow a project to run code, that code runs with your own permissions. It is stopped if it takes too long.

**What it can't promise:** passing checks doesn't mean the program is right, only that it does what the checks ask. In our own test, a to-do list passed every check while marking the wrong task as done. Read the change and try the program.

## The files

| File | Job |
|---|---|
| `core.py` | The task queue, the agent loop, the event log, and your decisions |
| `manager.py` | Turns an idea into a plan and steps, and checks both with plain code |
| `agent.py` | What each agent is told, how its reply is read, and what is kept from the old file |
| `review.py` | Compares the code before and after, runs the checks, and finds false claims |
| `runner.py` | Runs the checks in a separate process |
| `project.py` | File safety, checkpoints, and undo |
| `page.py` | Starts the installed browser with an empty profile, hands it the pages to check, and collects the results |
| `page.js` | Runs in that browser. Locks each page into a frame, uses it the way a person does, and reads what it shows |
| `try_browser.py` | Shows whether that works on your computer |
| `ollama.py` | Talks to the model |
| `__main__.py` | The terminal script |

Agents' answers are saved word for word next to the events, so you can always see what an agent really wrote.

Everything that happens becomes an event, such as "Builder started task 4", saved in `my_office/engine.db`. A screen can listen to events, but it can't change what they say. The states in them (waiting, working, in review, fixing, needs you) are the only source for what a character does in the office.

## Test it

No AI needed:

```bash
python -m unittest engine.test_engine engine.test_page
```

The tests for pages need Edge, Chrome, or Chromium. Without one, 6 of them are skipped.
