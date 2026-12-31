# Product Spec: Homegrown

**Name:** Homegrown software is software you build yourself instead of buying it. Here, the AI runs at home too.
**Status:** Draft v0.2, adds the 3D office
**Scope:** Version 1, beginner edition

## 1. Problem

New programmers can run a capable AI model on their own computer for free, but the path there assumes knowledge they don't have: which model fits, what quantization means, how to connect it to a coding tool. When it does run, they can't see what it is doing or tell whether its work is right, so its failures look like their own. Existing local coding agents mostly target developers who already live in a terminal.

### Similar projects

[Claw3D](https://github.com/iamlukethedev/Claw3D) is a 3D office for AI agents, and [Pixel Agents](https://github.com/pablodelucca/pixel-agents) shows coding agents as characters in a 2D office. Both show agents at work. This project is different in three ways: it is made for beginners, it checks every agent's claims against real tests, and the player does part of the work.

## 2. Objective

Take a beginner from zero to **building real, working projects with AI agents that run on their own computer**, learning to code along the way. The player runs a small 3D tech office where each character is a real part of the system.

### Principles

1. **Honest about capability.** Claims come from tests, never from marketing or model reputation.
2. **The office shows the truth.** A character only looks busy when real work is happening.
3. **Rewards follow real results.** Nothing is earned for clicks, messages, or daily logins.
4. **The player does part of the work.** Approving AI output is not learning.
5. **Walking is optional.** Anything done in the office can also be done from the office computer.
6. **One engine, many front ends.** The office, developer mode, and later terminal version share the same core.

## 3. Goals

| Goal | Target |
|---|---|
| Fast start | Install to first chat in under 20 minutes, excluding model download |
| Real outcome | 4 of 5 beginner testers finish a working project unaided |
| Honest claims | A task type labeled "Reliable" passes at least 80% of the time in the benchmark |
| Clear office | 4 of 5 testers can say what each agent is doing by looking at the office |
| Real learning | 4 of 5 testers can explain one function in their finished project |

## 4. Non-goals for version 1

- **An open world.** One office, done well. A larger world adds months of art without testing the core idea.
- **Agents working at the same time.** On a laptop with no GPU, agents share one model and one CPU, so splitting them would make each one crawl. They take turns.
- **Multiplayer or character customization.** Neither helps a beginner finish a project.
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

- As a beginner, I want to see what each agent is doing at a glance so that AI work is not a mystery.
- As a beginner, I want to ask a character about an agent so that I can learn what it is good and bad at.
- As a beginner, I want to see bad work get caught so that I learn not to trust AI answers blindly.
- As a returning player, I want to skip the walking so that the office never slows me down.
- As a beginner, I want the app to choose a model that fits my computer so that I don't have to understand model specs.
- As a beginner, I want to know when a task is likely to fail so that I don't blame myself for the model's limits.
- As a beginner, I want to talk through a vague idea and get a clear plan so that I know what I'm building.
- As a beginner, I want to undo any change so that I can experiment safely.
- As a beginner, I want finished projects I can show people so that my progress means something.
- As a developer, I want to see prompts, tool calls, and speed so that I can understand and tune the system.

## 6. The office

A warm, AI-themed tech office at golden hour, with two areas: the main floor and the player's own office.

| Character | Job | What drives it |
|---|---|---|
| **Player** | Walks around, talks to characters, does hands-on work at their own computer | The user |
| **Manager** | Turns a request into a plan and tasks for the user to approve | AI drafts the plan. Plain code assigns tasks and tracks progress |
| **Secretary** | Answers questions about each agent, its history, and its test scores | Saved logs and the report card. Says so when there is no record |
| **Reviewer** | Tests finished work, compares it with what the agent claimed, then approves it or sends it back | Plain code: real diffs and real test results |
| **Agents** | Do the tasks. Each appears at a desk when hired | The local AI model |

The floor has 7 agent desks. Version 1 fills 3 of them:

| Agent | Work |
|---|---|
| **Builder** | Writes new functions and small scripts |
| **Fixer** | Finds and fixes bugs |
| **Upgrader** | Adds features to code that already works, including across two files |

Each job matches a task type in the benchmark, so every agent has a real report card.

Agents may share the same AI model with different instructions. The Secretary says so when asked.

### Core flow

1. **Set up:** the app checks RAM, GPU, and disk space, then recommends a model.
2. **Ask:** the player picks a guided quest or tells the Manager an idea.
3. **Plan:** the Manager returns a short plan. Nothing starts until the player approves it.
4. **Build:** one agent works at a time. The others visibly wait their turn.
5. **Contribute:** the player completes at least one step at their own computer.
6. **Review:** the Reviewer runs the tests. Failed work goes back to the agent's desk, up to 3 times.
7. **Approve:** the player reads the change and accepts or rejects it.
8. **Earn:** a passing project awards XP and goes on display in the player's office.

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
- [ ] Works on a separate copy, and shows every change as a diff before applying it to the project
- [ ] Creates a Git checkpoint before each applied change
- [ ] Undo restores the previous checkpoint in one click
- [ ] Runs tests after changes and stops after 3 failed fix attempts
- [ ] On stopping, explains what failed and offers a smaller step
- [ ] If a change passes its own tests but something that worked before is different, shows both and asks the user which is right, before any fix attempt

**R5. Safety**
- [ ] File tools reject paths outside the project folder, including through symlinks
- [ ] Generated code runs only after the user allows it for that project, always with a time limit
- [ ] The app states plainly that approved code runs with the user's own permissions and is not fully sandboxed
- [ ] The local server listens only on 127.0.0.1 and requires a per-session token
- [ ] No prompts, code, or usage data leave the computer

**R6. Quests and rewards**
- [ ] Ships with 3 guided quests, each ending in a working project
- [ ] Every quest has at least one user step: predict output, fix a planted bug, or explain a change
- [ ] Quest tests cover empty and unusual cases. In the benchmark, at least 9 wrong answers passed their practice tests, mostly because of an empty list or a score below zero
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

**R9. The office**
- [ ] The player can walk through the main floor and their own office with the keyboard, and look around with the mouse
- [ ] One key switches between third person and first person
- [ ] Walking up to a character or the computer shows a clear prompt to interact
- [ ] A new agent appears at a free desk when hired
- [ ] Finished projects appear as objects in the player's office
- [ ] A reduced motion setting turns off camera sway and decorative animation

**R10. Honest characters**
- [ ] Every agent shows one state: idle, waiting, working, in review, fixing, or needs you
- [ ] States come only from engine events. No state is faked or put on a timer
- [ ] At most one agent shows as working at a time
- [ ] The Manager's plan is checked by code: every task needs an agent, a goal, and a way to test it
- [ ] The Secretary answers only from saved records, shows the source, and says "I don't have a record of that" otherwise
- [ ] The Reviewer's decision comes from the diff and tests (R8), never from an AI opinion
- [ ] When work is rejected, the Reviewer shows what the agent claimed next to what really happened

**R11. The office computer**
- [ ] Opens each agent directly to see its task, output, and history, and to give it instructions
- [ ] Shows the roadmap, current progress, diffs, tests, portfolio, and settings
- [ ] Opens from anywhere with one key
- [ ] Every action in the office can also be done here, with no 3D required
- [ ] The app can start straight to the computer on machines that cannot run the 3D office

**R12. Performance**
- [ ] The office aims for 60 frames per second on the target laptop when no agent is working, and never drops below 30. It lowers its own detail to get there
- [ ] While an agent works, the office lowers its detail and frame rate so the AI loses no more than 10% of its speed
- [ ] The office pauses drawing when its window is hidden or the computer screen is open

### P1: should have

- **Developer mode:** a toggle that reveals context usage, tokens per second, quantization, prompts, tool logs, and model selection. It never bypasses R5 or R8.
- Skill map covering topics such as loops, functions, files, and debugging
- Export a project for publishing to GitHub

- Agents for the other 4 desks
- Two more quests
- Sound and music, with a mute button

### P2: later

- Several agents working at once, on computers strong enough or with cloud models
- More rooms, office upgrades, and character customization
- Terminal front end
- More languages
- Optional cloud models using the user's own key
- Community-made quests

## 8. Architecture

```text
3D office | Office computer | Terminal (later)
                   |
       Local API and live event feed
                   |
                 Engine
  task queue, agent loop, tools, tests, checkpoints
         |                       |
      Ollama                SQLite + Git
```

| Part | Choice | Reason |
|---|---|---|
| Engine | Python | Matches the language users learn |
| Models | Ollama | Handles downloads, quantization, and hardware support |
| Office computer | Local web UI | Works alone if the 3D office is off or not finished |
| 3D office | Three.js | Runs in the browser and shares code with the computer screens |
| Characters and furniture | Free low-poly models with licenses that allow reuse | Fast to draw and no custom art needed |
| Progress data | SQLite | One local file, no server |
| Undo and history | Git | Reliable, and teaches a real tool |

- The engine never imports UI code. It sends events, such as "Builder started task 4", and the office only displays them.
- One task queue decides which agent works. This keeps memory use to one loaded model and stops agents from editing the same files at once.
- The engine has its own small agent loop, because the loop is where this project is different: plain code decides what passes, one task runs at a time, and the player approves every change. It needs only Python, Git, and Ollama. Other agent loops were not compared in detail.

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

**Result, December 2026:** `qwen3.5:4b` passed 83% (79% on coding tasks alone), so the project continues to phase 2 with it as the default model. `qwen2.5-coder:7b` passed 76% and `granite4:tiny-h` passed 71%. When `qwen3.5:4b` could see its errors and try up to 3 fixes, its coding score rose from 79% to 91%. See the [full results](benchmark/RESULTS.md). The 3D speed test in R12 is still to come.

## 10. Phases

| Phase | Deliverable | Exit condition |
|---|---|---|
| 1. Benchmark | Tasks, runner, results table, and a speed test of a simple 3D scene next to a working model | Decisions made using section 9 and R12 |
| 2. Engine | Task queue, events, R3, R4, R5, R8, driven by a simple script | One small project finished end to end |
| 3. Office computer | R1, R2, R6, R7, R11 | One quest finished using only the computer screens |
| 4. The office | R9, R10, R12 | Beginner test in section 11 passes |
| 5. Expand | Developer mode, more agents and quests, then terminal | Testers return in week two |

**The portfolio release is the end of phase 4**, with a 2-minute demo video, published benchmark results, and a README explaining the design decisions.

**The engine works**, as of December 2026: `python -m engine` takes a project from an idea to a finished program. With `qwen3.5:4b`, it has built three:

| Project | What the player had to do |
|---|---|
| Tip splitter, rebuilt with the latest version in under 6 minutes | Correct a number in the plan, ask for one missing rule, and report 1 problem |
| To-do list that saves to a file | Spot a bug, correct a check, and retire an old one |
| Expense tracker in three files | Correct the steps 4 times, give a stuck agent one hint, leave out one pointless step, and report 2 problems after trying the program |

The expense tracker needed two attempts. The first got stuck on its second step, and the engine kept improving during the second. Each project changed the design:

- **Agents drop code.** The model often returned only its new function, which would have deleted the rest of the file. The engine now puts the missing parts back and says so.
- **The Manager's checks can be wrong.** It sometimes gets an answer wrong or writes a check that proves nothing. Plain code rejects the ones it can recognize, the player reads the rest, and a stuck task points out checks that may be the mistake.
- **Wrong checks break good code.** The first version of the expense file was right, but bad checks failed it, and the agent then made it worse. A step's checks now share saved files, and a stuck task keeps its best version.
- **A sample screen beats a list of checks.** The Manager now writes what the finished program looks like in use, and the real program must show the same lines. It gets this right more often, and a beginner can read it. About 1 sample in 5 still has a wrong line, so the player has to read it.
- **Change one thing, with the last answer in view.** Asked to correct one line, the model started over and lost the parts that were right. It now edits its last answer. For a program that exists, it edits the real screen.
- **Passing checks is not the same as working.** The to-do list passed every check while marking the wrong task as done, and the agent then claimed a fix it hadn't made. The tip splitter handled a typing mistake only in the one question where the sample showed it. Every follow-up now needs a check that fails first and passes after.
- **Agents need the whole picture.** Planning a change from a list of function names gave wrong checks. Reading the real code gave the right one.

**The office is connected**, as of December 2026: `python -m office` opens the 3D office with the same team in it, and a whole project can be planned, built, tried, and undone from the office computer. Two more projects were built that way, on a computer with 4 processor cores and no GPU:

| Project | The AI worked for | What the player had to do |
|---|---|---|
| Password checker in two files, plus one feature added later | 15 minutes | Correct two steps, spot a wrong rule that had passed its check, write the proof for the fix, and stop an agent that went the wrong way |
| Unit converter | 7 minutes | Report 1 problem after trying the program, and write the proof for the fix |

The engine kept improving during the first one, and the converter's steps were asked for twice, because the first set led to two more fixes. What changed:

- **Numbers get lost between the plan and the steps.** The plan said a strong password has 10 characters. The agent used 16, and the check passed anyway. Plain code now sends the steps back if a number from the plan is missing.
- **The sample needs the whole plan.** Working only from the last step, the Manager left the menu and the second conversion out of the converter's sample 4 times out of 4. With the plan in view, it showed everything 4 times out of 4.
- **The Manager copies its own instructions.** A question from the example in its rules turned up in a real sample, and some samples stopped halfway. Plain code now recognizes both and asks again.
- **Show the code instead of describing it.** Told to import finished functions instead of copying them, the agent still copied them in 2 of 3 tries. With the exact import line in its instructions, it did so in 0 of 3.
- **The player can write the proof.** When the Manager can't turn a problem into a check that fails, the player types what the screen should show. The engine makes sure it fails before the fix.
- **Nobody can know what a game of chance will show.** "Guess the number" ended in a dead end. The Manager could not write a single right check for it, and the games it made up broke their own rules. Such a program is now built in one step, and the check is that it runs without an error. The player reads what it really showed, with every pick of the computer, and decides. In 9 runs with 5 such programs, 8 gave a program without errors on the first try, 1 to 3 minutes after the plan was approved. One of those added up the wrong dice, and only the real screen gave it away.
- **A change needs an example that shows it.** Asked to say "Very close!" for guesses within 5 of the number, the Manager kept the old guesses, 5 and 10, and claimed in 3 of 3 tries that they are close to 42. Told that it may change what the player types, it used 38 in 3 of 3 tries. Old lines that no longer fit then, such as the number of tries, are corrected by running the real program.
- **An error message has to say what to do.** The ninth run, a hangman game, failed 4 times in a row with the same error from Python: a variable "is not associated with a value". With one plain sentence about the cause and the way out, 3 of 3 tries fixed it.
- **A check must not depend on the clock or the day.** A correct countdown ran into the time limit, so checks now skip any waiting. A check that already failed before a change is left out, instead of being blamed on the agent.
- **A new feature can make an old check wrong.** Asked to convert kilograms to pounds as option 3, the agent got it right on its first try. But an earlier check still wanted to see "3 is not an option," so the work was sent back twice, and the button to remove that check would only have appeared after 3 failed fixes. When a program works but shows something else, plain code can't tell a new feature from a mistake. The player can, so the app now asks right after the first try and shows both screens. For the same request, the agent then needed one try and 93 seconds.
- **Leaving code alone is easier than restoring it.** In a test, a step added a goodbye message but also reworded an old line, and the player wanted the old line back. The agent first got its own changed code and was asked to restore that line. With four different wordings, its first reply was never right, and three times it deleted the goodbye message too. Now it starts over from the code before its change, with the old lines on its list of checks, and 3 of 3 first replies were right. That doesn't help when the request itself asks for the new way: the agent made the same change again. So the player is then asked again right away, and can say what to do instead.

The office has since been opened and walked through on the target laptop. How long the team takes there is unknown, and the speed test in R12 is still open.

**The graphics were rebuilt** in December 2026, to reach 60 frames per second on a laptop without its own graphics card. Whatever stays the same is now worked out once and saved: the room's shadows, and all light that bounces off walls and furniture. Each person is one smooth body instead of 20 parts. That paid for a 3D terrace, a river, and a town outside the windows, for wood, concrete, and fabric with real grain, and for more things on the desks. In a software renderer, a frame is still 1.3 to 1.6 times faster than before while walking, and about 1.2 times faster while standing still. It needs 50 to 110 draw calls instead of 270 to 555. Whether that is enough for 60 on the target laptop is not measured yet. If it is not, the office lowers its own sharpness first.

**All three quests were built early**, during phase 1, because they need no AI. They test the game loop: get a job, change code, pass a review, earn a reward.

**Phase 3 is the safety net.** It is a complete, usable app without any 3D, so the project can still ship if the office runs late.

If time runs short, cut in this order: decorations, then the Upgrader, then quests from 3 to 2. Never cut R2, R5, R8, or R10.

## 11. Beginner test

Five people with little or no coding experience each install the app on their own computer and finish one quest without help. Record completion, time to first chat, where they got stuck, whether they could tell what each agent was doing, and whether they can explain one function in their project.

## 12. Risks

| Risk | Response |
|---|---|
| The 3D office takes over the project | Build the engine and computer screens first, use one room and ready-made models |
| 3D graphics slow down the AI | Speed test in phase 1, before any art, with limits in R12 |
| Walking around gets old | One key opens the computer from anywhere (R11) |
| The office looks like existing projects | Lead with the Reviewer, honest states, and learning |
| Managing agents replaces learning to code | Required hands-on step at the player's own computer |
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
