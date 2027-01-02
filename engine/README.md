# Engine

The part of the [spec](../SPEC.md) that lets AI agents on your own computer build a small Python program, or a project with its own page, with you: a tracker, a page for your bank file, a website, or a small game. It has no screens of its own. The [3D office](../office/README.md) shows what it does, and a simple terminal script can drive it too.

## Try it

You need Python 3.10 or newer, Git, and [Ollama](https://ollama.com). Download the model once:

```bash
ollama pull qwen3.5:4b
```

Ollama keeps earlier questions in memory, so the engine unloads the model after every 10 questions. Optional: if you start Ollama yourself, `LLAMA_ARG_CACHE_RAM=0 ollama serve` keeps its memory from growing at all.

Then, from the project's main folder:

```bash
python -m engine
```

Close it whenever you like. Your work is saved, and the same command continues it. Projects are normal folders in `my_office/builds/`. The office uses the same ones, so close it first.

## Can your computer check web pages?

Projects can have a [page of their own](#projects-with-a-page). Their checks use the browser that is already installed, without a window. This shows whether that works on your computer, and if not, why:

```bash
python -m engine.try_browser
```

It needs no AI, and nothing leaves your computer. If a browser without a window doesn't work, it tries the same in your normal one.

To see how well the AI does with pages on your computer, let the team add five features to the tracker. It writes down every result, including the failures. Without a graphics card, this takes 10 to 30 minutes:

```bash
python -m engine.try_features
```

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

## Big plans, and working while you are away

This works for projects with a page.

- **A plan with more than 4 features is built in parts.** Each part ends with something you can use. Only the next part is planned step by step, from what the page really is by then.
- **A stuck step doesn't stop the others.** The Manager splits it in two once, without asking. If that doesn't help, the team goes on with the steps that don't need it. Plain code decides which ones do, from the names that each step adds.
- **The team can work alone,** on up to 10 steps. Type `alone` when the steps are on the screen. Every step needs a check, because nobody is there to look. Plug the laptop in and leave it open: the app asks the computer to stay awake until the work is done.
- **Nothing in your project changes meanwhile.** When you are back, you go through the steps one at a time. If you throw one away, the steps that need it go too. If the app was closed in between, it goes on after the last finished step.

## Projects with a page

A project can run as a page instead of in the terminal. Then it starts from a page that works already, and the agents add one feature at a time to its three files: `index.html`, `style.css`, and `script.js`.

| It starts from | What works already |
|---|---|
| **A list that you fill in** | Adds, deletes, sorts, and adds up expenses, and keeps them |
| **A page for your bank file** | Reads a CSV file from your bank, and shows for each month what came in, what went out, and what is left. |
| **A website** | Three parts and a menu, and it fits on a phone |
| **A game** | Two paddles, a ball, a score, and buttons for Start, Stop, and Restart |

The Manager suggests one of them, or the terminal, from the words in your idea. You can switch until you approve the plan. Before that, the app says how often changes to this page worked in our tests. [The numbers](../SPEC.md#build-3-starting-points)

- **A step keeps your words.** When each wish gets its own step, the step says exactly what you approved, and the Manager only adds a title. A small model that says it again leaves out half of it, or adds a word that changes the check.
- **Some mistakes are repaired or explained without the AI.** A value that hides its own function, as in `const total = total(entries)`, gets another name. And if a page writes the right words but something else replaces them, the agent is told what took their place.
- **The AI picks the check, and plain code does it.** The Manager only says what kind of feature it is. Plain code uses the page the way a person does, and works out the right result itself. You can pick another kind of check. For a list, it makes up three entries:

  | Kind | What has to happen after the three entries |
  |---|---|
  | Adds up | The total is right, also for each choice, such as each category |
  | Sorts | The entries are in the right order |
  | Deletes | One is gone, and the others are still there |
  | Refuses | A wrong value isn't added, and the page says something |
  | Keeps | Everything looks the same after closing and opening the page |
  | Asks for something new | The form has the new field, and the page shows what was entered |
  | Adds a choice | The form offers the new choice, and the list shows it |
  | Has a button | After a click, the button has done what it says: sorted, shown only some entries, deleted them, copied one, or undone the last deletion |
  | Shows words | The page shows them when they belong there, such as for an empty list, above a limit, or for a date before today, and they are gone again when they don't |

  The others bring their own:

  - **Bank file:** made-up files in three layouts, with every month added up to the cent. Files with odd lines, and files that it can't read. Groups, limits, a chart, a search, and the payment for a loan.
  - **Website:** every menu item leads somewhere, every picture has a description, and the page fits on a phone. New parts, prices, pictures, and answers that open with a click.
  - **Game:** it is really played, with the keys held down. The ball has to come back, Stop has to stop it, and Restart has to clear the score. A computer opponent, a winner, more speed, sounds, and new parts.

- **Some checks always run.** The page can't have errors, and the checks of earlier steps still have to pass. What you entered before a change, or the bank file you opened, has to survive it. After deleting every entry, none of them and no old total may be left.
- **Pages are locked in.** They open in a browser that is already on your computer, in a frame that can't reach your files, the internet, or the office. What a page saves is kept in `saved.json` in the project's folder, outside of Git.
- **You can take it with you.** Saved as one file, the page opens with a double-click and needs nothing else. It starts empty, and it is no longer locked in.

To use the page with your own data, open it in the office. Without Edge, Chrome, or Chromium, pages can't be checked.

## What it promises

- **The agent's words never count as proof.** The list of changes comes from the code itself, and results come from running the checks. If an agent says it changed something that it didn't, you get a warning.
- **"Done" means tested.** A change without checks says "Not tested", even after you accept it.
- **Nothing leaves your computer.** The engine only talks to Ollama at `127.0.0.1`, and ignores any proxy settings.
- **Nothing disappears by accident.** Small models often send back only the part they worked on. The engine keeps the rest of the file and tells you what the agent left out.
- **Agents only touch their own project.** They can only name plain Python files, or the three files of a page, and links to other places are refused.
- **Python programs are not in a sandbox.** After you allow a project to run code, that code runs with your own permissions. It is stopped if it takes too long.

**What it can't promise:** passing checks doesn't mean the program is right, only that it does what the checks ask. In our own test, a to-do list passed every check while marking the wrong task as done. Read the change and try the program.

## The files

| File | Job |
|---|---|
| `core.py` | The task queue, the agent loop, the event log, and your decisions |
| `manager.py` | Turns an idea into a plan and steps, and checks both with plain code |
| `agent.py` | What each agent is told, how its reply is read, and what is kept from the old file |
| `shift.py` | Which step can be next, which ones need each other, and how a big plan is split into parts |
| `awake.py` | Keeps the computer awake while the team works alone |
| `pages.py` | The Manager's part for pages: which steps an idea needs, and what kind of check fits each one |
| `starts.py` | The pages that a project can start from, and which one fits an idea |
| `features.py` | Turns a kind of check for a list into steps on the page, and works out the right result |
| `kinds.py` | The same for the bank file, the website, and the game |
| `javascript.py` | Finds the parts of a script, to keep what an agent left out and to compare what it says with what it did |
| `review.py` | Compares the code before and after, runs the checks, and finds false claims |
| `runner.py` | Runs the checks in a separate process |
| `project.py` | File safety, checkpoints, and undo |
| `page.py` | Starts the installed browser with an empty profile, hands it the pages to check, and collects the results |
| `page.js` | Runs in that browser. Locks each page into a frame, uses it the way a person does, and reads what it shows |
| `starts/` | The files of those pages |
| `try_browser.py` | Shows whether that works on your computer |
| `try_features.py` | Lets the team add five features to the tracker, and writes down how each one went |
| `ollama.py` | Talks to the model |
| `__main__.py` | The terminal script |

Agents' answers are saved word for word next to the events, so you can always see what an agent really wrote.

Every wrong answer also goes into `failures.jsonl` in the project's folder, with its task, its checks, the files the agent got, what was wrong, and the model. `asks` marks an answer that changed an earlier step, where you decided which way is right. The file is outside of Git and never leaves your computer. If you showed a mistake on a page, the check in it has what you had entered there.

Everything that happens becomes an event, such as "Builder started task 4", saved in `my_office/engine.db`. A screen can listen to events, but it can't change what they say. The states in them (waiting, working, in review, fixing, needs you) are the only source for what a character does in the office.

## Test it

No AI needed:

```bash
python -m unittest engine.test_engine engine.test_page engine.test_features engine.test_javascript engine.test_pages
```

The tests for pages need Edge, Chrome, or Chromium. Without one, 48 tests are skipped, two of them in the office.
