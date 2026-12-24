# Product Spec: Local AI Coding Companion

**Working title:** Miasma Manager (rename pending)
**Status:** Draft v0.1
**Scope:** Version 1, beginner edition

## 1. Problem

New programmers can run a capable AI model on their own computer for free, but the path there assumes knowledge they don't have: which model fits, what quantization means, how to connect it to a coding tool. When it does run, nothing tells them what the model can reliably do, so its failures look like their own. Existing local coding agents mostly target developers who already live in a terminal.

## 2. Objective

Take a beginner from zero to **building real, working projects with an AI that runs on their own computer**, learning to code along the way.

### Principles

1. **Honest about capability.** Claims come from tests, never from marketing or model reputation.
2. **Rewards follow real results.** Nothing is earned for clicks, messages, or daily logins.
3. **The user does part of the work.** Approving AI output is not learning.
4. **One engine, many front ends.** The beginner app, developer mode, and later terminal version share the same core.

## 3. Goals

| Goal | Target |
|---|---|
| Fast start | Install to first chat in under 20 minutes, excluding model download |
| Real outcome | 4 of 5 beginner testers finish a working project unaided |
| Honest claims | A task type labeled "Reliable" passes at least 80% of the time in the benchmark |
| Real learning | 4 of 5 testers can explain one function in their finished project |

## 4. Non-goals for version 1

- **Terminal version.** Comes after the beginner app proves itself.
- **Cloud models.** Local only, unless the benchmark fails its gate (section 9).
- **Languages other than Python.** One language keeps tests and quests dependable.
- **Training or fine-tuning models.** Effort goes into the harness around the model.
- **Accounts, leaderboards, or payments.** They add a backend without testing the core idea.
- **Large or existing codebases.** Small local models are weakest there.

## 5. Users

**Primary: the beginner.** A student or new developer with little Python, a typical laptop, and no experience running models.

**Secondary: the curious developer.** Wants the same app with the internals visible.

### User stories

- As a beginner, I want the app to choose a model that fits my computer so that I don't have to understand model specs.
- As a beginner, I want to know when a task is likely to fail so that I don't blame myself for the model's limits.
- As a beginner, I want to talk through a vague idea and get a clear plan so that I know what I'm building.
- As a beginner, I want to undo any change so that I can experiment safely.
- As a beginner, I want finished projects I can show people so that my progress means something.
- As a developer, I want to see prompts, tool calls, and speed so that I can understand and tune the system.

## 6. Core flow

1. **Scan:** detect RAM, GPU, and free disk space, then recommend a model.
2. **Choose:** pick a guided quest or brainstorm an idea.
3. **Plan:** brainstorming ends in a short spec the user approves.
4. **Build:** the AI proposes small changes as readable diffs. The user approves or rejects each one.
5. **Contribute:** the user completes at least one step personally.
6. **Verify:** tests run. Failures go back to the AI for a limited number of retries.
7. **Earn:** a passing project awards XP and enters the portfolio.

## 7. Requirements

### P0: must have

**R1. Setup and model recommendation**
- [ ] Starts from a double-click, with no terminal commands
- [ ] Recommends one model and explains why in plain language
- [ ] Shows download size and checks disk space before downloading
- [ ] Resumes an interrupted download
- [ ] If no supported model fits, says so clearly and stops

**R2. Report card**
- [ ] Rates each task type Reliable (80%+), Shaky (50 to 79%), or Not recommended (under 50%)
- [ ] Uses shipped benchmark results, plus a short check on the user's machine for speed and basic function
- [ ] States which results were measured locally and which were shipped
- [ ] Warns before Shaky or Not recommended tasks and offers a smaller version

**R3. Brainstorm mode**
- [ ] Cannot create, edit, or run files
- [ ] Produces a spec with a goal, features, and checks for "done"
- [ ] Nothing is built until the user approves the spec

**R4. Code mode**
- [ ] Shows every change as a diff before applying it
- [ ] Creates a Git checkpoint before each applied change
- [ ] Undo restores the previous checkpoint in one click
- [ ] Runs tests after changes and stops after 3 failed fix attempts
- [ ] On stopping, explains what failed and offers a smaller step

**R5. Safety**
- [ ] File tools reject paths outside the project folder, including through symlinks
- [ ] Generated code runs only after user approval, with a time limit
- [ ] The app states plainly that approved code runs with the user's own permissions and is not fully sandboxed
- [ ] The local server listens only on 127.0.0.1 and requires a per-session token
- [ ] No prompts, code, or usage data leave the computer

**R6. Quests and rewards**
- [ ] Ships with 5 guided quests, each ending in a working project
- [ ] Every quest has at least one user step: predict output, fix a planted bug, or explain a change
- [ ] XP is awarded only when tests pass and the user step is complete
- [ ] Repeating a completed quest gives no additional XP

**R7. Portfolio**
- [ ] Saves each finished project as a normal folder with Git history and a README
- [ ] Shows which parts the user wrote and which the AI wrote
- [ ] Projects run without this app installed

**R8. Verified changes**

Small models sometimes say they made a change they did not make. In the pilot benchmark, `granite4:tiny-h` did this in 3 of its first 5 failed answers.
- [ ] The summary of what changed is built from the actual diff, never from the model's description
- [ ] Test results come from running the tests, never from the model
- [ ] The model's own explanation is labeled as unverified and shown below the diff and test results
- [ ] If the explanation names a file, function, or class as added or changed and the diff does not contain it, the app shows a warning
- [ ] If no tests cover a change, the app says "Not tested" instead of implying success
- [ ] A step is marked done only when its tests pass, whatever the model says

### P1: should have

- **Developer mode:** a toggle that reveals context usage, tokens per second, quantization, prompts, tool logs, and model selection. It never bypasses R5 or R8.
- Skill map covering topics such as loops, functions, files, and debugging
- Export a project for publishing to GitHub

### P2: later

- Terminal front end
- More languages
- Optional cloud models using the user's own key
- Community-made quests

## 8. Architecture

```text
Beginner web UI | Developer mode | Terminal (later)
                      |
                 Local API
                      |
                   Engine
   agent loop, tools, tests, checkpoints, progress
          |                       |
       Ollama                SQLite + Git
```

| Part | Choice | Reason |
|---|---|---|
| Engine | Python | Matches the language users learn |
| Models | Ollama | Handles downloads, quantization, and hardware support |
| Interface | Local web UI | Friendlier than a terminal, simpler than a native app |
| Progress data | SQLite | One local file, no server |
| Undo and history | Git | Reliable, and teaches a real tool |

The engine never imports UI code. Before writing an agent loop from scratch, evaluate reusing an existing open source one with a compatible license.

## 9. Benchmark

This is built first because the report card, quests, and model choice depend on it.

- **Tasks:** 20 beginner-level Python tasks, 4 in each group: write a function, fix a bug, build a small script, edit across two files, and turn an idea into a plan
- **Scoring:** automatic tests for the 16 coding tasks, a fixed checklist, also scored automatically, for the 4 planning tasks
- **Machine:** a 16 GB laptop with no GPU
- **Models:** `qwen2.5-coder:7b`, `qwen3.5:4b`, and `granite4:tiny-h`
- **Runs:** 5 per task per model, so each group rating rests on 20 runs
- **Recorded:** pass or fail, time, tokens per second, loaded model size, model version, and quantization
- **Integrity:** the model never sees the grading tests
- **Retries:** measured separately from the same first answers, with up to 3 fixes based on practice tests. The decision below uses the one-attempt score

| Best model's pass rate | Decision |
|---|---|
| 60% or higher | Continue to phase 2 |
| 40 to 59% | Narrow to the task types that pass, then continue |
| Below 40% | Stop and revisit cloud models or minimum hardware |

These thresholds are starting assumptions, not industry standards.

## 10. Phases

| Phase | Deliverable | Exit condition |
|---|---|---|
| 1. Benchmark | Tasks, runner, results table | Decision made using section 9 |
| 2. Engine | R3, R4, R5, R8, driven by a simple script | One small project finished end to end |
| 3. Beginner app | R1, R2, R6, R7 | Beginner test in section 11 passes |
| 4. Expand | Developer mode, then terminal | Testers return in week two |

**The portfolio release is the end of phase 3**, with a 2-minute demo video, published benchmark results, and a README explaining the design decisions.

If time runs short, cut from 5 quests to 3 before cutting anything in R2, R5, or R8.

## 11. Beginner test

Five people with little or no coding experience each install the app on their own computer and finish one quest without help. Record completion, time to first chat, where they got stuck, and whether they can explain one function in their project.

## 12. Risks

| Risk | Response |
|---|---|
| Local models are too weak | Benchmark gate before any UI work |
| The model claims work it did not do | Build summaries from the diff and test results, and flag claims that do not match (R8) |
| Users approve everything without learning | Required user step in every quest |
| Rewards feel hollow | Tie XP to verified results and a usable portfolio |
| Slow responses on laptops without a GPU | Measure speed during setup and set expectations up front |
| Generated code causes damage | Approval, folder limits, time limits, checkpoints, and a clear warning |

## 13. Open questions

**Blocking phase 3**
- Is 16 GB RAM without a GPU a workable minimum?
- Which operating system ships first?
- What is the final name?
