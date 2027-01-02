# Local model benchmark

Tests how well local AI models handle beginner-level Python work on an ordinary laptop. The results decide which model the app recommends and what its report card says. See section 9 of [SPEC.md](../SPEC.md) and the [results so far](RESULTS.md).

## Run it

You need [Python 3.10 or newer](https://www.python.org/downloads/), [Ollama](https://ollama.com/download), and about 13 GB of free disk space.

1. Download the models:

   ```bash
   ollama pull qwen2.5-coder:7b
   ```

   ```bash
   ollama pull qwen3.5:4b
   ```

   ```bash
   ollama pull granite4:tiny-h
   ```

2. From the main project folder, confirm the grader works. This takes about a minute and uses no AI:

   ```bash
   python -m benchmark check
   ```

3. Do one quick pass to see how fast your computer is:

   ```bash
   python -m benchmark run --runs 1
   ```

4. Run the full benchmark:

   ```bash
   python -m benchmark run
   ```

The full benchmark is 300 answers and can take several hours without a GPU. Plug the laptop in, turn off sleep, and close other programs so the speed numbers are fair. Press Ctrl+C to stop at any time. The same command picks up where it left off.

Results are saved in `benchmark/results/`: `REPORT.md` is the summary, `results.jsonl` holds every answer, and `retries.jsonl` holds every retry.

5. Optional: when the full benchmark is done, see how much retries help:

   ```bash
   python -m benchmark retry
   ```

Run the benchmark and the retries one after the other, not at the same time, or they will slow each other down.

### Changes to web pages

```bash
python -m benchmark pages
```

The app's own engine makes ten changes to two small pages, the expense tracker and a to-do list, three times each. There are five sets: `--set first`, `fresh`, `third`, `fourth`, and `fifth` (the default). The engine and its checks were improved by looking at what went wrong in the first four, so only the fifth one gives a fair score. Without a graphics card, this takes one to three hours. It needs Edge, Chrome, or Chromium.

- **The agent sees the checks that the app would use.** It gives up to 3 answers and then gets up to 3 fixes, as in the app.
- **Other checks decide whether the change is right.** They were written by hand, and the agent never sees them. So the report also shows how often the app says "passed" when the page is wrong.
- **One change in the first set is about looks**, and the app has no check for that. The engine accepts it untested, and only the hidden checks say whether it worked. The other sets have none, because nothing in build 2 can change that.

To see what the three answers cost on your computer, give every change one answer first, and then three. The report shows the time for each step and the most memory that Ollama took:

```bash
python -m benchmark pages --runs 1 --drafts 1 3
```

For the bank file, the website, and the game, there are five typical requests each. Here the Manager makes the steps and picks the checks too, so this tests the whole way from a wish to a page:

```bash
python -m benchmark pages --set starts --runs 1
```

The set `starts2` has five others for each. They were written before the engine was changed because of the first ones, so they show whether a change helps in general:

```bash
python -m benchmark pages --set starts2 --runs 1
```

One big project tests building in parts, with the team working alone. It starts from a long wish with twelve things:

```bash
python -m benchmark project
```

The report says how many steps were accepted, changed nothing, or got stuck, which wishes were left out because the Manager found no check, and which of the twelve things the page really does. The page itself is saved beside it, in `my_office/tries/`. Ctrl+C and the same command work here too.

### The coding tasks, done by the app itself

```bash
python -m benchmark coding
```

The main test asks the model directly. This one gives the 16 coding tasks to the app's own engine, as steps with checks, five times each. As in the app, the agent sees the checks before its first answer. So the two results can't be compared one to one.

`python -m benchmark check` proves that all 80 changes can be done: a finished answer passes, and the unfinished page doesn't.

### Libraries for charts, tables, a database, and games

```bash
python -m benchmark libraries
```

Can the AI use Chart.js, Tabulator, sql.js, and Kontra at all? The app's own engine gets five typical requests for each of them, three times each: once with the library and a short page of its commands, and once without. That is 120 changes.

1. First, without the AI, it loads every library in your browser and judges scripted answers, 40 right ones and 20 with a mistake. If anything is wrong there, it stops and says what. Only this part: `python -m benchmark libraries --check`
2. Then the AI starts. Every answer is saved right away, and the same command goes on after Ctrl+C. Each library gets its first tries before any gets its second ones.
3. The report says for each library how many pages were right, wrong but passed, or stuck, and how long it took. It also says what the rule decides, which was written down in the [spec](../SPEC.md) before the first answer.

As soon as the missing tries can't change the decision about a library anymore, the command skips them. The report says how many, and why.

Nothing is downloaded. The libraries are in `engine/libraries/`, and a file that was changed is never used.

### The graphics chip and newer models

```bash
python -m benchmark laptop
```

Most laptops have a graphics chip built into the processor. Ollama can use it, but leaves it alone unless it is told to. This command:

1. Gives `qwen3.5:4b` one pass on that chip, and a few of the same tasks on the processor. The chip is better only if it is clearly faster and still right, because some chips give wrong answers.
2. Downloads the newer model that did best on the development computer, and gives it 5 passes and the retries wherever it is faster. `qwen3.5:4b` repeats its retries too, because the practice tests now have more cases.
3. Shows a report next to the results you already have.

It starts its own Ollama for this and stops it at the end, so your settings stay as they are. Keep the Ollama app open, and don't use the office meanwhile. Ctrl+C and the same command work here too.

**Safety:** this runs AI-written code on your computer with your permissions. It runs in a temporary folder with a time limit, but it is not sandboxed. The tasks are harmless, so the risk is low.

## Models

Chosen to fit in 16 GB of RAM without a GPU, and to be different from each other.

| Model | Download | Why it is included |
|---|---|---|
| `qwen2.5-coder:7b` | 4.7 GB | Built for coding |
| `qwen3.5:4b` | 3.3 GB | Smaller general model |
| `granite4:tiny-h` | 4.2 GB | Mixture of experts, so it runs fast on a CPU |

To test others, use `--models name1 name2`.

## How it works

There are 20 tasks, 4 in each group: write a function, fix a bug, build a small script, edit across two files, and turn an idea into a plan. Each task runs 5 times per model with fixed seeds and the same settings. The main score is one attempt, with no error feedback.

- **Code tasks** pass only if every hidden test passes. The model never sees the tests.
- **Plan tasks** pass only if the plan has the right sections, enough features and checks, no code, and covers what the user asked for.

If a task, test, or grading rule changes, old results are ignored automatically.

### Retries

Retry mode starts from the saved first answers to the coding tasks, so both scores compare the same answers:

1. The answer is checked with **practice tests**, which are separate from the hidden tests.
2. If any fail, the model sees the errors and tries again, up to 3 times. If it sends back the same code, it is told so and given more randomness.
3. The final answer is scored with the **hidden tests**, which the model never sees.

The report shows both scores, plus how many answers retries fixed, how many they broke, and how many were wrongly marked done (practice tests passed but hidden tests failed). Plans are left out because they have no practice tests. The phase 1 decision always uses the one-attempt score.

## Limits

- **Small sample:** each group has only 4 different tasks, and 5 runs of one task are not 5 independent results. Treat ratings as a guide, not a precise measurement.
- **Plan grading checks structure and coverage, not quality.** A dull plan can pass.
- **Memory** is the loaded size Ollama reports, not the true peak for the whole computer.
- **Thinking mode is off** because it is too slow on a CPU. Models that can think may do better with it on.
- **Retries need good tests.** The practice tests cover the rules in each prompt. A free-form project without tests like these will gain less.
- **Practice and hidden tests check the same rules** with different values, except where only one case exists, such as an empty list. In January 2027, practice tests for empty lists and numbers below zero were added. They show the model mistakes that only the hidden tests caught before, so scores with retries from before and after can't be compared.
