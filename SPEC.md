# Product Spec: Homegrown

**Name:** Homegrown software is software you build yourself instead of buying it. Here, the AI runs at home too.
**Status:** Draft v0.4, adds the plan for the next four builds (section 14) and the phases after them (section 15)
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
- **Languages beyond Python and those of web pages.** Terminal projects use Python, and browser projects (section 14) use HTML, CSS, and JavaScript. Fewer languages keep tests and quests dependable.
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

**R1. Setup and model recommendation** (planned as phase 12, in section 15)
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

**Result, December 2026:** `qwen3.5:4b` passed 83% (79% on coding tasks alone), so the project continues to phase 2 with it as the default model. `qwen2.5-coder:7b` passed 76% and `granite4:tiny-h` passed 71%. When `qwen3.5:4b` could see its errors and try up to 3 fixes, its coding score rose from 79% to 91%, and to 95% in January 2027, with better practice tests. See the [full results](benchmark/RESULTS.md). The 3D speed test in R12 is still to come.

## 10. Phases

| Phase | Deliverable | Exit condition |
|---|---|---|
| 1. Benchmark | Tasks, runner, results table, and a speed test of a simple 3D scene next to a working model | Decisions made using section 9 and R12 |
| 2. Engine | Task queue, events, R3, R4, R5, R8, driven by a simple script | One small project finished end to end |
| 3. Office computer | R1, R2, R6, R7, R11 | One quest finished using only the computer screens |
| 4. The office | R9, R10, R12 | Beginner test in section 11 passes |
| 5. Expand | The four builds in section 14. After them, developer mode, more agents and quests, then terminal | Testers return in week two |
| 6 to 11. Bigger projects | Section 15 | Section 15 has one for each phase |
| 12. Easy setup | R1, as planned in section 15 | Section 15 has it |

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

**A real beginner has not tried the app yet.**

- [ ] A real beginner tries the app. Until then, nothing public may claim that beginners can use it

Five people with little or no coding experience each install the app on their own computer and finish one quest without help. Record completion, time to first chat, where they got stuck, whether they could tell what each agent was doing, and whether they can explain one function in their project.

**Simulated beginner test.** Until people have tried it, an AI plays a first-time programmer. It starts without any knowledge of this project, uses only what the app shows, and everything it does and gets stuck on is written down. That finds unclear words, dead ends, and bugs. It can't show whether a person understands the app, enjoys it, or learns from it: an AI reads every word, never gives up, and can already program. So it replaces none of the goals in section 3.

- [x] The simulated beginner test has run, and its results are written down here

**Results, January 2027.** One run with the real model on the development computer. The goal was a page that tracks spending, with a note on each expense, and then one more wish. The simulated beginner was "Sam", who has never programmed.

| Part | Result |
|---|---|
| Get the page with a note | Worked, after about 6.5 minutes of waiting |
| Use it for two expenses | Worked. Both were still there after the next change |
| Add "Games" to the categories | **Sam would have given up.** Carried on past that point, it took about 9 more minutes and a check that had to be removed |

| What went wrong | What happens now |
|---|---|
| No kind of check fits "one more choice in a list", so the steps for "Games" came back without a check 3 times out of 3. "Try again" only repeated that | Fixed. There is a kind for it now, "It adds a choice to a list". If no kind fits, the screen says so and opens the list of checks |
| The form for picking a check was preset to "When the list is empty". That gave the check "must show 'Games', and no longer after the first entry", which no right page can pass | Fixed: nothing is preset |
| The agent then spent its 3 fixes on a page that was already right, and the advice was too hard to understand | The advice is clearer. The red button still says "Let the agent try again" |
| The plan listed what the page lacks as if those were its features, and so seemed to refuse the note | Open |
| The Secretary says "Tell the Manager", but not where the Manager is. The quest marker leads to the quiz game, not to an own idea | Open |
| At the end, it said "Nothing is waiting. This is a normal folder with Git history" instead of "Your page is ready" | Fixed |
| A step that an earlier one had already done was still shown for a decision, with no changes | Open |
| Checks such as "Their Note is 149, 490, and 33" read like homework. "Python", "terminal window", "model", and "agents" were not understood either | Open |
| Nothing says how long a step usually takes | Open |

Asked afterwards, Sam could not say how the Upgrader differs from the Builder, and knew that the page worked from using it, not from the word "Passed". Two other complaints came from the test tool: lists that ignored the mouse, and a click on the Manager that did nothing.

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

Section 14 names the three biggest risks of the next builds.

## 13. Open questions

**Blocking the beginner test**
- Is 16 GB RAM without a GPU a workable minimum?
- Which operating system ships first?

**Blocking build 3**
- Which banks' files should the finance starting point read first?

## 14. The next four builds

Planned in January 2027. Build 1 is done and tested on the target laptop. Build 2 is finished too, except for one check that was missed by one answer and moved to build 4. Build 3 is done, with a smaller promise than planned. Build 4 is written, and two of its boxes were missed, so it promises less too. The four builds are phase 5, in this order. Their goal: a beginner can build a tracker, a finance tool, a website, or a small game that really works, on a laptop without a graphics card.

| Build | What the player gets | Size |
|---|---|---|
| 1. Browser projects with real checks | Projects with their own page. The Reviewer types and clicks like a person before the player sees the work | Large |
| 2. Second model and one-function edits | Fewer steps that get stuck | Medium |
| 3. Starting points | Finance, website, and game projects that work from the first minute | Medium |
| 4. Milestones, then the night shift | Projects with more than 5 steps, and a team that works while the player is away | Large |

Rules for all four:

- Each build is one pull request. The next one starts when every box under "Done when" is checked.
- A build that misses its numbers gets smaller, not bigger.
- The simulated beginner test (section 11) comes before build 2. The one with real people is still open. It no longer holds up the builds, only public claims.
- Terminal projects keep working as they do now, and their tests don't change.
- No new 3D work. New states use the signs and screens the office already has.

### What the tests showed

Throwaway tests from January 2027, with `qwen3.5:4b` unless it says otherwise, on a computer with 4 processor cores and no graphics card. Most ran only once, so they show what can work, not how often.

| Question | Result |
|---|---|
| Can the model build a whole project from one request? | No. Pong passed 6 of 9 checks, a loan calculator 5 of 9, and an expense tracker 7 of 8. The tracker forgot everything when its page was closed |
| Can it add one feature at a time to a small working page? | With help. Pong got to 9 of 9. `qwen3.5:4b` managed 2 of the 5 features, and `qwen2.5-coder:7b` the 3 it got stuck on |
| Do long functions hurt? | Yes. The same change was right after 28 seconds in a page with short functions, and wrong after 195 seconds in one with long functions |
| Can a page be checked without installing anything? | Yes. Python starts the browser that is already there, without a window. A check takes about 1.5 seconds, even when it plays 20 seconds of Pong |
| Can the model write such checks? | No. Written freely, 1 of 5 was usable. With a strict form to fill in, 0 of 5 |
| Can it choose checks from a list? | Yes. It only said what kind of feature it is and which field it is about, and plain code did the rest. The 5 checks for a tracker passed on a correct one and caught all 5 planted mistakes. For 20 features from 4 different apps, it chose right 17 times, in 2 to 9 seconds each |
| Can the player's own clicks become a check? | Yes, without any AI |
| Can a page be locked in? | Yes, with three locks. It could not reach the office, saved data, the local server, or the internet. A page stuck in an endless loop was stopped after 8 seconds |

### Three ways this can fail

1. **Checks pass while the page is wrong.** This is the biggest risk. A fake Pong that only printed a menu passed all 3 checks the Manager had written for it. So for a page, the AI chooses checks but never writes them, and a check counts only if it fails before the step.
2. **The laptop doesn't allow it.** Managed laptops can [forbid a browser without a window](https://learn.microsoft.com/deployedge/microsoft-edge-policies/headlessmodeenabled). Build 1 starts by testing that on the target laptop. If it is blocked, the open office page runs the same checks.
3. **It grows while nobody uses it.** No beginner has tried the app yet, and a simulated one (section 11) can't replace that. The sooner a real one does, the less gets built on guesses.

### Build 1: Browser projects with real checks

**Goal:** the player asks for an expense tracker with its own page, and it still has everything the next day.

**What the player sees**

- The plan says where the project will run: in the terminal or on its own page. The Manager suggests one, and the player can switch.
- Each step shows its checks as plain sentences, such as "Add three expenses. The total must be 847.75, and Food must be 47.25." If the Manager misunderstood the feature, the player picks the right kind of check from a list.
- "Try it out" opens the page inside the office computer.
- "That's wrong" keeps what the player just did on the page. They only add what should be there instead, and that becomes a check the fix has to pass.
- "Save as one file" makes a page that opens with a double-click, without this app. The page is no longer locked in then, and the app says so.

**How it works**

1. **A project is for the terminal or for the browser.** Each kind has its own rules for the AI, allowed files, and way to run checks. A browser project has three files: `index.html` for what is on the page, `style.css` for how it looks, and `script.js` for what it does. No libraries, and nothing from the internet.
2. **Checks use the page.** The engine opens it in a locked frame, in the installed browser, without a window, and with an empty profile. It fills in fields, clicks, holds keys, waits, and reloads, then reads what a person would see. Its own clock lets it skip the waiting. The engine does this itself, so it also works from `python -m engine`.
3. **The Manager chooses, plain code checks.** The Manager only says what kind of feature it is. Plain code makes up three entries, uses the page, and works out the right result itself:

   | Kind | What happens after the three entries |
   |---|---|
   | Total | Code adds them up, also for each category |
   | Order | Code sorts them and compares |
   | Delete | One is deleted. It must be gone, and the others must stay |
   | Refuse | A wrong value is entered. The page must say something and not add it |
   | Keep | The page is closed and opened again. It must look the same |
   | Words | The page must show words that the player chose. They can also depend on a limit, such as "Over budget" above 500 |
   | New field | The form must ask for something new, and the page must show what was entered |
   | New choice | The form must offer the new choice, and the list must show it |

   New field was added while building, because most requests for a tracker need it. New choice came after the simulated beginner test, which got stuck without it.

4. **Some checks always run:** no errors anywhere, the checks that came with the starting page, those of all earlier steps, one that enters things before the change and looks for them after it, and one that deletes every entry. None of them and no old total may be left then.
5. **Saving works in the locked frame.** The page uses the browser's normal `localStorage`, which a locked frame doesn't have. So the office stands in for it and keeps the data in a file in the project folder, outside of Git.
6. **R5 and R8 stay.** The player still has to allow a project before its code runs, although a locked page can do far less than a terminal program. The warning about changes that were claimed but never made learns to read JavaScript.

**What changes:** new files `engine/page.py`, `engine/page.js`, and `engine/try_browser.py`, which is the laptop test. In the engine, `core.py`, `project.py`, `agent.py`, `manager.py`, and `review.py`. In the office, `team.py`, `__main__.py`, and `web/build.js`. One new database column says what kind a project is, so saved projects keep working.

`engine/pages.py`, `engine/features.py`, and `engine/javascript.py` came on top of that, and so did `engine/try_features.py`, which adds the 5 features on the target laptop.

**Order of work:** the laptop test, the checker with the tracker's starting page, the engine, the Manager, the office, then 5 features on the target laptop.

**Details the tests turned up**

- The model can't judge where a project should run: it was right for 10 of 17 ideas. So a plain word rule suggests the place, and the player decides.
- The model picked the right kind of check for 12 of 12 features, but the details only for 9. Plain code now reads quoted words, limits, and choices from the request itself.
- Told only once to send just its changes, the model often sent whole files. With a reminder at the end, a small feature took 26 seconds instead of 208.
- The first feature that a real model added showed "undefined" for everything entered before it, and all checks passed. So that is checked now.
- On the development computer, `engine/try_features.py` got 4 of 5 features right in 8 minutes, in both runs. Counting the expenses failed each time: the model used the line that already showed "Over budget". The checks noticed it every time.
- **On the target laptop, 3 of the 5 features were really right.** The team's own checks said 4. All five took 15 minutes, on battery:

  | Request | The checks said | Really | Fixes | Time |
  |---|---|---|---|---|
  | A note for each expense | Passed | Right | 0 | 4 min |
  | The most expensive one first | Passed | Right | 0 | 2 min |
  | "Nothing here yet" for an empty list | Passed | **Wrong** | 0 | 2 min |
  | "Over budget" above 500 | Did not pass | Wrong | 3 | 5 min |
  | A count, such as "3 expenses" | Passed | Right | 0 | 2 min |

  The empty list was a false pass. After the last expense was deleted, its row and the old totals stayed next to "Nothing here yet", and no check ever deleted the last entry. Now one always does. It catches that answer, and the starting page passes it. The five features were not run on the laptop again.

  "Over budget" failed because all 4 answers hid the list above 500. The checks noticed it each time, but the fixes never left that first idea.
- On the development computer, the features accepted in the two earlier runs pass the new check too. A third run, with the new check, got all five right, and "Games" as a new category after them, with 1 fix. The finished page was also used by hand, and nothing was wrong. That is one run, and the laptop's 3 of 5 is the number that counts.
- It takes three locks to keep a page in. From a frame that is only marked as locked, 13 of 16 ways to send something out still worked. With rules inside the frame for what the page may load, 3 were left, all by opening another address. A rule on the page around the frame stops those too. The office's own page needs that rule before it can show a project.
- A browser contacts its maker by itself, even when it only shows a page on this computer. The one for the checks treats every other computer as not found.
- A frame has no size until the browser has drawn it once. Checks have to wait for that.
- A locked frame can't take the keyboard focus by itself, so the checker has to remember which field it used last.
- Words the check typed are still in their fields. They must not count as seen.
- Numbers are compared by value, so 10 and $10.00 are the same.
- Entries must never be in sorted order, and one category has to come twice. Otherwise, a page that can't sort or group passes.
- The amounts have to be new every time, so that a page with fixed words can't pass.

**Done when**

- [x] One command on the target laptop says whether its browser can run checks, and if not, why. Nothing else is built before that. Result in January 2027: everything works in Edge 159
- [x] The tracker has a starting page, and its checks catch all 5 planted mistakes: it never saves, deletes nothing, sorts the wrong way, adds up wrong, or accepts -5
- [x] A page that only shows the expected words fails, and so does a page that reports success by itself
- [x] A page stuck in an endless loop is stopped within 10 seconds, and the next check still runs. On the target laptop, it took 8 seconds
- [x] A page can't reach the office, the player's files, or the internet
- [x] "That's wrong" makes a check that fails before the fix, without any AI
- [x] The team adds 5 different features to the tracker on the target laptop, and every result is written down, including the failures. 3 of 5 were right, and one of the other two was a false pass
- [x] The report card says "Not measured yet" for browser projects
- [x] All existing tests pass unchanged
- [x] Every wrong answer is kept in a file in the project's folder, outside of Git, with its task, its checks, and the model. Phase 10 learns from it, and it shows which real requests fail

On the target laptop, all 305 Python tests passed (1 skipped), with Python 3.12 and Edge. That was before the last two checks were added. The 35 JavaScript tests ran only on the development computer, because the laptop has no Node.js.

**Left out:** games and drawings (build 3), more than one page, libraries, and data from the internet.

### Build 2: Second model and one-function edits

**Order:** the ten changes first, because nothing else can be judged without them. Then best of 3, then the second model. One-function edits were planned as the last step, but are skipped: build 1 already asks for only the functions that change, and no failure came from sending too much. The last step is a check for buttons instead.

**Goal:** more changes to web pages that are right, and fewer wrong ones that are marked as done. When this was planned, 91% of the benchmark's coding answers passed with up to 3 fixes. Better practice tests alone made it 95%. If project steps did equally well, 77% of projects with 5 steps would get through without a stuck one. Changes to web pages don't: of the first 30 tries, 18 were right, 7 were wrong but marked as done, and 5 got stuck. So that is where this build is measured.

**One-function edits**

1. The agent says in one or two sentences what has to change.
2. It picks 1 to 3 places from a list of parts that really exist, such as a function, a value, or a key handler. It can't answer anything else. One place is not enough: a new field needs the form, the function that adds, and the one that shows.
3. It gets those parts, the checks, and a map of the project: one line for every function, made by plain code. It returns only those parts, and may add one new function.
4. Plain code puts them in by name and runs all checks on the whole project.

Python code can already be split into parts (`pieces()` in `engine/agent.py`). JavaScript can too, since build 1. New files are still written whole.

**Second model**

1. The engine gets a list of models instead of one. After 3 failed fixes, it goes back to the code from before the step, and the second model gets 3 tries.
2. Only one model is in memory at a time. Switching took about a minute in the tests.
3. Two candidates are measured: `qwen2.5-coder:7b`, a 4.7 GB download, and `nemotron-3.5-bolt:e2b`. In the benchmark, the first one solved two tasks every time that `qwen3.5:4b` never solved on its first try.
4. It is optional. Without it, a stuck step waits for the player, as it does today.
5. The desk shows which model is working, and the Secretary can say which one solved a step.

**Best of 3**

1. The agent gives up to 3 answers to the same step, with more randomness than today. It stops at the first one that passes.
2. The checks pick the answer, not the AI.
3. Only then do the fixes start, from the best answer.
4. It costs time: up to 3 answers before the first fix. So it stays only if it gains on the fresh page changes.

**Measured on the fresh set** (`qwen3.5:4b` on the development computer, 30 tries each)

| Engine | Right | Wrongly marked done | Stuck | Median time |
|---|---|---|---|---|
| Before the fixes from the first set | 17 | 5 | 8 | 128 s |
| With all five of them | 18 | 5 | 7 | 123 s |
| With the three that stayed | 17 | 5 | 8 | 123 s |
| The same, with best of 3 | 19 | 3 | 8 | 169 s |
| Then `qwen2.5-coder:7b` | 23 | 5 | 2 | 174 s |
| Then `nemotron-3.5-bolt:e2b` | 22 | 5 | 3 | 174 s |

One more right answer out of 30 is too little to call a gain. So only the three fixes that catch a wrong page stay: a constant that gets a new value, a total that is missing for a second choice, and "null" on the page. The first one also explains the extra right answer. Two others changed no result and were taken out again: a longer explanation when a value hides a function of the same name, and another rule for when a reply replaces the whole script.

Best of 3 stays, but only for web pages. It got more right and fewer wrong ones marked as done. Nobody has measured it for the terminal, so nothing changes there. Two more right answers out of 30 are a small gain, within the noise of running the same thing again, and not a proven one. A step takes about 40% longer.

The fresh set has now decided which fixes stay, whether best of 3 stays, and whether a second model does. So it isn't untouched anymore, and a later build needs a new one.

Tries that a change can't affect were not run again: with best of 3, a step whose first answer passes goes exactly the same way.

The second model stays in the code, but turned off. Both candidates got more steps right, and both also marked more wrong ones as done. Nobody notices those, while a stuck step says so. In two of those four, the step asked for a button, and the model only wrote the button's name into a message.

**Check for buttons, tried and taken out again:** when a step calls something a button, such as "a button called Undo", and its check looks for those words, the page needed a real button with that name. It was scored on a third set of ten changes, written before the check and before anything was measured with it. Best of 3 ran there with and without the check, and then `qwen2.5-coder:7b` got one more chance.

**Measured on the third set** (`qwen3.5:4b` on the development computer, 30 tries each)

| Engine | Right | Wrongly marked done | Stuck | Median time |
|---|---|---|---|---|
| Best of 3, without the check for buttons | 14 | 11 | 5 | 123 s |
| The same, with the check | 14 | 10 | 6 | 119 s |
| Then `qwen2.5-coder:7b` | 16 | 11 | 3 | not comparable |

These are corrected scores. At first, they were 20, 19, and 21 right. The development computer runs on London time, and pages that are a day off in America counted as right there. Build 3 says more about it.

The check gained nothing here. It also changes what the agent is told, so the model writes different code, and one try more or less is noise. The fairer test is to run the check on pages that were already accepted without it:

| Pages accepted without the check, where the step asks for a button | Wrong ones it refuses | Right ones it refuses |
|---|---|---|
| Third set | 0 of 2 | 0 of 6 |
| Fresh set | 2 of 3 | 0 of 7 |

Both pages that it refuses came from second models, and it was designed from them. The wrong pages of `qwen3.5:4b` do have a real button, but the button does the wrong thing. So the check was taken out. What is missing is a check of what a button does, not of whether it is there. That is a lead for build 3.

**Measured on the target laptop** (January 2027, `qwen3.5:4b`, the third set, 10 tries each, plugged in except for 48 seconds at the start)

| Engine | Right | Wrongly marked done | Stuck | Mean time | Median time | Longest | Peak memory |
|---|---|---|---|---|---|---|---|
| One answer, then up to 3 fixes | 4 | 4 | 2 | 146 s | 89 s | 413 s | 5.5 GB |
| Best of 3, then up to 3 fixes | 5 | 5 | 0 | 122 s | 88 s | 298 s | 5.5 GB |

Best of 3 isn't too slow there, so it stays on. These tries can't show that it is faster or better: 7 of the 10 passed the app's checks with the first answer, where both ways do the same. Of the 2 that got stuck with one answer, best of 3 got one right and turned the other into a wrong one marked as done.

**Wrong but marked as done: 5 of 10 on the laptop, and 11 of 30 on the development computer.** Four changes were wrong both times on the laptop: marking late tasks, showing what is due tomorrow, sorting by name, and asking before deleting. Most of them go wrong only after a second entry, a tick, or a delete, which the app's checks don't try. That is the number that build 3 has to bring down.

The second model stays off. It solved 2 more steps, and marked 1 more wrong one as done. That is still so with the corrected scores.

**Memory:** while a model is loaded, Ollama keeps the state of earlier questions, up to 8 GB. After 30 questions, `qwen3.5:4b` needed 12 GB instead of 3, and the development computer ran out of memory when the second model was loaded. So the app unloads a model after 10 questions, and always before it loads another one.

Measured with 24 real questions to `qwen3.5:4b`, with short answers:

| Way | Most memory | Time for all |
|---|---|---|
| As Ollama does it | 7.1 GB, and still growing | not comparable, because other tests ran at the same time |
| Unloading after 10 questions | 5.7 GB | 803 s |
| Ollama started without this cache | 4.6 GB | 781 s |

With real steps, whose questions and answers are longer, it takes more: in 12 tries of the third set, the peak was between 4.9 and 7.1 GB, with the unloading.

Loading the model again cost 5 and 17 seconds, so about 4 seconds for an average step. Starting Ollama with `LLAMA_ARG_CACHE_RAM=0` would be even better, but Homegrown doesn't start Ollama, and a beginner would have to set that up on their own computer. So the app unloads.

On the laptop, the peak was 5.5 GB, so unloading after 10 questions stays. Above 8 GB, it would have been 5.

**What changes:** `agent.py`, `core.py`, `ollama.py`, and `manager.py` in the engine, `team.py` in the office, and a new set of tasks in the benchmark.

**Done when**

- [x] The benchmark has two sets of 10 changes to two small pages, each tried 3 times. Their checks are written by hand, and the agent never sees them. The engine was improved with the first set, so the second one, written before anything was measured with it, is only for scoring
- [x] The report card shows a rating for browser projects from those results. It was Shaky, with 20 of 30 on the development computer and 5 of 10 on the target laptop. With the corrected score of 14 of 30, it is Not recommended
- [x] One-function edits pass more often there than whole files. Otherwise, they are not used. They are skipped, because there was no failure that they would have fixed
- **Dropped:** the check for buttons gets more right or fewer wrong ones marked as done on the third set. It did neither: 14 right and 10 wrongly marked done with it, 14 and 11 without it. So it was taken out
- [x] The benchmark's practice tests have the cases they were missing: empty lists and numbers below zero. This came early, so that the long test on the laptop has to run only once
- [x] The 73 of 80 coding answers of `qwen3.5:4b` are measured again with them. If that alone reaches 76, the goal below moves up by as much as this gained. It did: 76 of 80 on the target laptop, with no right answer broken
- **Missed by one, moved to build 4, and missed there too, with 74:** in the existing benchmark, at least 76 of 80 coding answers still pass with up to 3 fixes, and no right answer gets broken. This replaced the higher goal from the rule above: the new practice tests reached the old one alone, and the 4 answers left were all one task, `format_duration`. Fixing that one would be tuning to the benchmark. The last run on the target laptop got 75, and no right answer was broken. The question isn't the same each time, because the errors shown to the model say how many seconds the tests took. That probably explains the one answer more or less, but it isn't proven. So the 76 before was partly luck. This benchmark also has its own loop for fixes, so it never showed whether build 2 kept the coding steps of the app working
- [x] The fixed engine, best of 3, and the second model are each kept only if they get more of the fresh changes right, without more wrong ones marked as done. Right, wrongly marked done, and stuck are reported separately
- [x] The last test on the target laptop shows the time per step with and without best of 3. If it is too slow there, best of 3 is turned off. It isn't: 88 s with it and 89 s without, for a typical step
- [x] Without the second model, everything works as before. It is off, and a step that gets stuck stops where it did

**Known limit:** the app has no check for how something looks, such as crossing out tasks that are done. Such a step is marked "Not tested".

**Left out:** the graphics chip, because it was no faster on the target laptop (11.1 tokens per second instead of 11.6). A bigger model and thinking mode. `qwen3.5:9b` needed 7.5 GB of memory and wrote 3.6 instead of 6 tokens per second. Thinking mode had no answer after 9 minutes.

### Build 3: Starting points

**Goal:** the AI changes something that already works, instead of starting with an empty page.

A starting point is a small working project with its own checks and its own kinds of checks to choose from, as in build 1. Each of these rules comes from a test that failed without it:

- **It works from the first second,** so every step starts from something that runs.
- **It is made of short functions with clear names,** none longer than 30 lines.
- **Whatever a function does shows up right away.** On the first Pong page, a text only appeared at the next redraw, and the step "say who won" failed 11 times.
- **It is code, not a list of commands to learn.** With only a list, the AI made up a command that didn't exist and passed 1 of 8 checks.

| Starting point | Works on the first day | What people will ask for | Kinds of checks it adds |
|---|---|---|---|
| Finance | Reads a CSV file from a bank and shows totals for each month | Categories, budget limits, a chart, paying off a loan | Right to the cent, odd rows, an empty file |
| Website | Three sections, a menu, and contact details | A price list, opening hours, a gallery | Every menu item leads somewhere, it fits on a phone, every picture has a description |
| Game | Two paddles, a ball, a score, start, stop, and restart | A computer opponent, levels, sounds | A key moves the right part, the ball bounces, a restart clears everything |

- **Finance:** money is counted in whole cents. Rounding and interest come from finished functions with their own tests, so the AI uses them instead of writing the formulas. The bank file is read inside the locked frame, so it can't leave the laptop.
- **Game:** a check can't read a drawing. So the game draws everything with two helper functions that also note the name and place of each part. A check can then say: "Hold W for half a second. The left paddle must move up."

**What changes:** a new folder `engine/starts/` with one folder for each starting point, the checker in `engine/page.js`, and the Manager, which suggests one.

**First of all: fewer wrong pages marked as done**

Build 2 left 5 of 10 changes wrong but marked as done on the target laptop. The cause was the same in most of them: for a line such as "This month: $40.00", "Most: Rent", or "Next: Bread", the app only looked for the words, never for the value beside them. Three things changed:

- **A new kind of check: "It works out something from the entries".** The app adds its own entries and works out the right value: a count, a sum, an average, the highest or lowest, the largest group, or the earliest or latest date, for all entries, this month, today, or one choice. Then it looks for that value beside the words, and looks again after one entry is deleted.
- **A button has to keep doing its work.** A filter still has to filter after another entry is added. A button that changes ticked entries gets one ticked entry first, and one that must not add anything twice is checked for that.
- **An empty list has to look like the first day.** After everything is deleted, no number or name that came from an entry may be left.

To see whether the checks refuse right pages, they ran on all 78 pages that the app had ever marked as done in the benchmark. Each change got the kind of check that fits it best today:

| Pages marked as done | How many | Refused now |
|---|---|---|
| Wrong | 19 | 18 |
| Right | 59 | 0 |

The one that is still accepted says "Added" when it shouldn't. This is the best case, for two reasons: these pages led to the checks, and in the app the Manager has to pick the kind. The fourth set led to some of them too. So the fifth set, written before anything was measured with it, is the fair one.

On the target laptop, the fifth set got 6 of 10 right, 2 wrongly marked as done, and 2 stuck. Both wrong ones had no fitting kind of check: one page showed Sunday for a Monday, and one a sum in place of a percentage.

How much of that comes from the new checks was measured afterwards, in January 2027, on the development computer. The same ten changes ran there with the last version before these checks:

| Fifth set, one try each | Right | Wrong, but marked as done | Stuck |
|---|---|---|---|
| Without the new checks, development computer | 1 | 6 | 3 |
| With them, target laptop | 6 | 2 | 2 |

Ten tries on two computers are a weak comparison, but the difference is large. On the fourth set, an early version of the new checks made almost none: 2 right, 5 wrong, and 3 stuck with it, and 1, 4, and 5 without it. All pages from the development computer were judged as in New York.

After the laptop's result, these were added:

- **The day of the week of each entry, and the percentage of one choice,** are worked out like any other result.
- **An example that changes is never checked for only a part of it.** For "such as 40 left over", looking for "left over" would accept any number. If the Manager can't work it out, it says so, and the player picks a check.
- **Pages are checked late in the evening, or just after midnight east of London.** A page that takes the day in London for today then shows the wrong one.
- **The agent is told how to read a date,** if the page has one. Of 108 saved pages, 13 read one in a way that is a day off in America, and 9 of them had counted as right on the development computer, which runs on London time. The benchmark now judges as in New York.

**Then: the Manager has to pick the right check**

The best check doesn't help if the Manager picks another one. On the target laptop, two of the first three requests for the bank file failed because of that. One check had a bracket as its limit instead of $500. The other one looked for bars of the money that came in, while the person had asked for what went out, so no right page could pass it. Five things changed:

- **A step keeps the player's words.** The Manager only adds a title. When it said a wish again, it left out half of it: for the search in the bank file, its step only asked for a field, and not for a shorter list. The check then expected something that the agent had never heard of. That made two more of the five requests for the bank file fail.
- **The Manager reads what it can choose from.** Before, its answer was only bent into one of the allowed ones, and it never saw the others.
- **What the wish says itself counts more than the answer:** a limit such as $500, a button or a field that is named, "today", "the biggest".
- **A click is sorting, copying, or deleting everything only if the wish says so.** Otherwise the check only looks whether the click changes something.
- **A check looks at more of what a wish says about a game.** "The game stops" means that the ball has to stand still, and "the ball bounces off it" means that it has to turn around there. Two pages were marked as done without that: one only said who won, and one only drew a wall.

This is how often the real model picked the check that fits, for wishes whose right answer was written down first:

| Wishes | Before | With these five | In phase 6, after the later rules |
|---|---|---|---|
| 49 from the five sets, which led to these rules | 20 | 39 | 41 |
| 20 new ones, written before the last rule | 8 | 15 | 15 |

Ten more wishes were written down for the two newest kinds of results. All 6 about a percentage or a day of the week got the right check. Of the other 4, three got a check that refuses a right page. Two of those are fixed since: "16 days left" was taken for a number of entries, and "Rent: 2 times" counted everything. "Per day on average" still gets the average of the entries.

One in four of the new ones is still wrong. The player sees the check for every step before the work starts, and can pick another one.

**Made smaller: what the three starting points promise now**

The target laptop tried 5 typical requests for each one, and then 5 fresh ones after the Manager got better at picking checks. None of the three reached 4 of 5 in the second round, so there is no third one:

| Starting point | Round | Worked | Stuck | Wrong, but passed its checks |
|---|---|---|---|---|
| Bank file | First, at 60a36dd | 1 of 5 | 4 | 0 |
| | Second, at e10024b | 1 of 5 | 4 | 0 |
| Website | First, with the corrected check | 4 of 5 | 1 | 0 |
| | Second | 3 of 5 | 0 | 2 |
| Game | First | 2 of 5 | 1 | 2 |
| | Second | 0 of 5 | 1 | 4 |
| Together | First, with the corrected check | 7 of 15 | 6 | 2 |
| | Second | 4 of 15 | 5 | 6 |

**The last column is the worst one,** because a beginner believes it. In 10 of the 11 misses of the second round, the check that the Manager picked didn't test the wish. Some of its words came from an example in the app and not from the wish, or it left out half of the wish, such as the 30 seconds after which a game ends. Build 4 works on that.

So this is all that they promise:

- **Each one works from the first second,** and its own checks pass and catch planted mistakes. For the bank file, that means three layouts, right to the cent, and a plain message when it can't read a file.
- **Changes to them are not promised.** Before the player approves a plan, the app says for each starting point how often changes to it worked in our tests, and how often they were wrong although it said that they were done. The expense tracker says it too, with the numbers of the fifth set.
- **The project still only changes when the player accepts a step.**

**Done when**

- [x] Each starting point passes its own checks, and they catch 5 planted mistakes
- [ ] For each one, the team tries 5 typical requests on the target laptop, and at least 4 work. **Missed twice, so the promise is smaller now.** The numbers are above
- [x] The finance one reads CSV files with three different layouts, and says so plainly when it can't read one. The layouts follow common exports of banks in the United States, with made-up payments only
- [x] All three work without an internet connection. They are single pages without any outside address, and the locked frame would block one
- [x] For 10 typical ideas, the Manager suggests the right starting point at least 8 times, and the player can switch. It gets 9 right, and the ideas were written before its rules were tried on them

**Left out:** live prices, bank connections, publishing a website, and 3D games.

### Build 4: Milestones, then the night shift

**Goal:** finish projects with 10 to 20 steps. This is the chance that no step gets stuck, calculated, not measured:

| Steps that work | 5 steps | 10 steps | 20 steps |
|---|---|---|---|
| 91%, as in December 2026 | 63% | 40% | 16% |
| 95% | 77% | 60% | 36% |
| 98% | 90% | 82% | 67% |

Even at 98%, a long project gets stuck sooner or later. So one stuck step must not stop everything else.

**Milestones**

1. The Manager splits a big idea into milestones of up to 5 steps. Each one ends with something the player can use.
2. Only the next milestone is planned step by step. After it, the player tries the project, and the Manager plans on from the real code.
3. All questions come before the first step of a milestone.
4. Every step says which earlier steps it needs. If one gets stuck, the team goes on with those that don't need it.
5. A stuck step is split into two smaller ones once, without the player having to ask.

**The night shift**

1. The player approves up to 10 steps and leaves. More would build on things nobody has looked at.
2. The team works on a copy. The real project doesn't change.
3. A step counts as done only if its check failed before and passes now.
4. In the morning, the player goes through the steps one at a time, sees each change and its checks, and accepts or rejects it. Rejecting a step also drops the ones that need it. There is no "accept all" (principle 4).
5. The app asks the computer to stay awake until the work is done, and says up front that the laptop has to be plugged in and open.

**What changes:** a new table for milestones, and new columns for steps: their milestone, what they need, and whether they were split. In `core.py`, the work no longer stops at the first stuck step. A new file, `shift.py`, decides which step can be next, and `awake.py` keeps the computer awake. A second Git folder was planned for the copy, but isn't needed: every finished step already waits in the database, and each one builds on the finished ones before it. The project's folder changes only when the player accepts one. If that changes the lines that a later step stands on, the later step is done again.

**What the first big projects showed**

On the development computer, the big project with twelve things was stopped after 2 hours, in the middle of its second part of three. Four things had passed their checks, and two were stuck, also after they had been split. Two causes stood behind most of it, and neither was about what the step asked for:

- **A value hides the function that it comes from,** as in `const total = total(entries)`. That line always fails, and the error only says "before initialization", so the agent moved the function around and sent the same line again. It is in 105 of 1,062 saved answers. The app now gives the value another name itself. In the project, that alone makes 10 of the 11 answers with it pass their check. Of all the saved pages that were accepted, it changes none.
- **The page has one line for messages, and every step wants it.** The agent wrote "Biggest: $724.50" there, and the count of the step before replaced it at once. The app only said that the page doesn't show "Biggest". Now it says what the page wrote, where, and what took its place. Whether the agent gets further with that is not measured yet.

The second run, with both fixes, got past the two steps that had been stuck. It showed two more mistakes of the app:

- **A button that isn't connected to anything** looked as if it did the wrong thing. The app said "Every entry was deleted, but the page still shows 161" although the click had done nothing, and the agent corrected the wrong place three times. Now the app says that nothing on the page changes after a click, and what the button needs.
- **A new warning took the place of an older one.** The app asked the player which of them is right. But both can be there, so now the step goes back to the agent, unless the wish says that one replaces the other.

In the third run, here and on the target laptop, the wish for a button called Oldest first got lost, in two different places:

- **On the laptop, the plan had 11 features instead of 12.** The line was missing, and nothing said so.
- **Here, the plan had all 12, but without the name of the button.** It only said "a toggle button", so there was no name that a check could click on. This command leaves out a step without a check, and it didn't say so either. In the app, the player would have been asked to choose a check.

**Built with phase 6:**

- If an idea for a page is already a list, its lines become the features word for word, and each one gets a step of its own. The Manager only writes the rest of the plan.
- For any other idea, and after every change to a plan, the app compares names, numbers, and words in quotes with the plan. If one is missing, the player sees the whole sentence before they approve the plan. A wish without any of these can still get lost unnoticed.
- The command names every wish that it leaves out because the Manager found no check.

**What the coding tasks showed before they were measured**

The laptop's run stopped after 4 of 80 answers, because the 8 tasks that start from code crashed. Running all 16 tasks through the app with their own right answers then showed that one could never pass: the app puts back every function that an answer leaves out, so renaming one was impossible. That would have cost 5 of the 80 answers. Now a part isn't put back if the wish says to rename, remove, or replace exactly that one. The checks, the tasks, and the hidden tests stay as they were, and so do the 4 answers, because nothing changed for tasks without starting code.

**What build 3's second round led to**

In 10 of its 11 misses, the check didn't test the wish. These rules are general, and none was made for one of those 15 requests:

- **A check can only ask for what the wish says.** Every name, number, and text in it has to be in the wish. Otherwise the Manager picks again, and if nothing fits, the app says that it found no check. The model no longer reads examples such as "Haircut: $30", because it answered with them.
- **A kind of check is offered only if the wish can mean it.** The one for a bar chart needs a word such as "chart" or "bar" in the wish. Only the three kinds that look for words on the page are always offered.
- **The app says what no check looked at.** That is a number in the wish that no check uses, or a condition such as "After 45 seconds" when the check only looks for words. The step isn't simply done then: the app asks the player to try that part.
- **What was on the page stays.** After every step on a bank file, a website, or a game, the parts, menu items, buttons, and pictures from before must still be there, unless the wish says to replace or remove something. It refuses none of 65 accepted pages from real models, and none of 65 right answers written by hand.

Measured with the real model on three sets of 15 wishes. Each set was written down before the rule that it tests. "Right" means a fitting check, or no check if the app has no kind for the wish, or if the page already does what it asks:

| Set | Code | Right | of them: fitting check | Wrong check | Fitting check missing |
|---|---|---|---|---|---|
| 1 | before | 7 | 7 | 7 | 1 |
| 1 | only words from the wish, and 7 kinds need a certain word | 10 | 7 | 5 | 0 |
| 2 | before | 10 | 10 | 5 | 0 |
| 2 | the same rules as in set 1 | 11 | 9 | 4 | 0 |
| 2 | every kind needs a certain word | 11 | 10 | 4 | 0 |
| 3 | before | 9 | 9 | 6 | 0 |
| 3 | every kind needs a certain word, and a text to look for has to be given in the wish | 12 | 7 | 2 | 1 |

The last row counts, because nothing was changed after it. Wrong checks went from 6 to 2, and that cost 2 of 9 fitting ones:

- "payments with amazon in them are shopping" has none of the words for a group, so a weaker check took its place.
- For "show Left is the champion", the model answered only "champion", which isn't a text that the wish gives.

If a fitting check is missing, the app says so, and the player picks one or tries the page without it. A wrong check says "passed", so it is worse. But 2 of 15 still get through, and the promise of build 3 stays as small as it is.

What the rules can't see is a wish whose words are all in the check, but with another meaning.

**Done when**

- [ ] A project with 3 milestones and at least 10 steps is finished on the target laptop. **Missed: all 3 parts ran to the end, but 9 steps were accepted.** The promise is smaller now, see below
- [x] When one step is made to get stuck, every step that doesn't need it still gets done
- [x] After a night, the real project is unchanged until the player accepts a step
- [x] Rejecting a step removes the ones that need it, and the checks of the rest still pass
- [x] If the app closes or the laptop sleeps, the shift goes on from the last finished step
- [ ] Moved here from build 2, where 75 of 80 missed it by one: at least 76 of 80 coding answers pass with up to 3 fixes on the target laptop, and no right answer gets broken. Before that is measured, the time that the tests took is left out of the errors shown to the model, and the steps go through the app's real engine, because that is what players use. One run counts, whatever it says. **Missed: 74 of 80.** The other half is met: no right answer got broken. The promise is smaller now, see below

**The big project was missed by one step, and the promise is smaller**

One run on the target laptop at commit `d27a151`: one long wish with twelve things, all 3 parts to the end, 91 minutes, with nobody there.

| Step | Result | Answers |
|---|---|---|
| Nothing here yet | Accepted | 1 |
| Count | Accepted | 1 |
| Games | Accepted | 1 |
| Over budget | Skipped | 11 |
| Biggest expense | Accepted | 4 |
| Average, first half | Accepted | 14 |
| Average, second half | Changed nothing | 0 |
| Careful | Accepted | 4 |
| Start over | Accepted | 2 |
| Undo, first half | Skipped | 12 |
| Undo, second half | Left out, because it needs the first half | 0 |
| Only Food | Accepted, but wrong | 4 |
| Note | Accepted | 1 |

- **9 steps were accepted.** The command's own report says 10, because it also counts the second half of the average, which had nothing left to do.
- **8 of the 12 things really work,** by checks that the agents never see. Over budget and Undo were skipped, Oldest first was never in the plan, and Only Food is wrong.
- **So 1 of 9 accepted steps was wrong.** Only Food passed its own check, but it changes the totals, and the wish says that they stay the same.
- Over budget and Undo took about 32 minutes of the AI's time and ended with nothing.

There is no second run for a better number. **The promise is now: the team works through a project in 3 parts alone, to its end, and doesn't get held up by a stuck step. Of twelve things, 8 worked on the target laptop. An accepted step can still be wrong, so the player has to try each one.**

**The same code on the development computer** had been started before the laptop's result was known, and finished later. All 3 parts ran to the end too, in about 150 minutes, with other tests running at the same time:

- 8 steps with real changes were accepted. 6 of the 12 things really work: Games, the biggest expense, the average, Careful, Start over, and the note.
- **2 of the 8 accepted steps are wrong:** "Nothing here yet" didn't come back after the last expense was deleted, and "Over budget" was gone when the page was opened again. Both had passed their own checks, which never looked at that.
- The count, Undo, and Only Food were skipped. Oldest first was left out: the plan had lost the button's name, and the Manager found no check.

**In both runs together, 3 of 17 accepted steps were wrong, each because of a gap in the checks.** With phase 6, these three gaps are closed: words for an empty list have to come back after the last entry is deleted, a warning that belongs to the entries has to be there when the page is opened again, and if a wish says that the totals stay the same, the check looks at that. Since the gaps came from these twelve wishes, the same wishes can't show how much it helps.

The command now counts steps that changed nothing separately, and saves the time after every step.

**The coding goal was missed, and the promise is smaller**

One run on the target laptop, `qwen3.5:4b` without the graphics chip, 16 tasks with 5 answers each, through the app's real engine. Answers 1 to 4 ran at commit `ea1e90a` and the other 76 at `1a0ce13`, after the crash described above was fixed. Part of the run was on battery.

| | Result |
|---|---|
| Right at the first try | 59 of 80 |
| Right with up to 3 fixes | 74 of 80 (8 needed one fix, 4 needed two, 3 needed three) |
| Right answers broken | 0 |
| Wrong answers accepted | 0 |
| Stuck | 6: `format_duration` twice, `expenses` twice, `low_stock` twice |
| Functions, bugs, scripts, two files | 18, 20, 18, and 18 of 20 |
| Time per answer | Median 44 seconds, longest 427 seconds, 100 minutes in total |

All 24 answers to the six stuck ones were graded with the hidden tests too, and every one is wrong. So no check refused a right answer.

The goal was 76. There is no second run, and no fix for one of these tasks, because that would be tuning to the benchmark. **The promise is now: about 9 of 10 small Python tasks like these pass with up to 3 fixes, and the app says so when one is stuck.** These 16 tasks were also used while the app was improved, so for new tasks the number may be lower.

**Left out:** several agents at the same time, and work that starts by itself.

## 15. After the four builds: phases 6 to 12

Planned in January 2027. The goal is a free, local app in which AI agents reliably build small, working projects for beginners. From there, it grows toward spreadsheets, data tools, data science, and strategy games. It gets there by extending starting points that already work, not by writing big apps from scratch. Phase 12 was added at the end, because a beginner can't be asked to install three programs in a terminal first.

The rules of section 14 apply here too: one pull request for each phase, every box checked before the next one starts, and a phase that misses its numbers gets smaller. Everything stays free, works offline, and runs on a 16 GB laptop. The details of a phase are planned when it is next, with what the ones before it have shown.

| Target | Today | Goal |
|---|---|---|
| Coding answers in the benchmark that pass, with fixes | 92% (74 of 80, through the app's engine) | 95 to 97% |
| Projects with 5 steps and no stuck one | 68%, calculated from that | 75 to 85% |
| Longest finished project | 9 accepted steps, and 8 of 12 things that work | 30 or more, in modules |

### Phase 6: Libraries stored locally

**Goal:** charts, tables, and games that would be too much code for the AI to write.

Planned in January 2027. Nothing is built before every box of build 4 is checked or openly made smaller.

**The libraries**

Four, and never more than 5, because each one is more code to trust and more for the AI to get wrong:

| For | Library | Version | License | Size | Why this one |
|---|---|---|---|---|---|
| Charts | Chart.js | 4.6.5 | MIT | 233 KB | A chart needs only names and numbers, and a check can ask it what it shows |
| Tables | Tabulator | 6.7.1 | MIT | 455 KB, and 28 KB of styles | Editing, sorting, and sums are built in, and its cells are normal text that a check can read |
| A database | sql.js, which is SQLite | 1.17.0 | MIT, and SQLite is in the public domain | 1,439 KB | Real SQL, with everything in one file |
| 2D games | Kontra | 10.0.2 | MIT | 33 KB | Draws in a way that a check can follow, and is small enough to read |

Together, they add 2.2 MB to the app. These were left out:

- **uPlot** (MIT, 51 KB) is smaller than Chart.js, but wants times as numbers of seconds. It is the second choice if the model can't use Chart.js.
- **KAPLAY** (MIT, 189 KB) does more than Kontra, but is almost six times as big. Kontra's last version is from 2024, so KAPLAY is the second choice here.
- **Handsontable** isn't free for every use, and **Phaser** is far more than a small game needs.

**How they run in the locked frame**

All four ran in the app's own locked frame on the development computer, without an error and without any change to its rules:

- **The app puts the library into the page,** as text above the page's own code. Nothing is loaded, so no address is needed. Only a project that uses a library gets it.
- **SQLite comes as plain JavaScript.** The usual file is WebAssembly, and the frame blocks that. Plain JavaScript is about twice as big and probably slower, but the rules stay as strict as they are.
- **The library isn't part of the project's files.** The AI can't change it, doesn't read it, and only gets a short page with the few commands that it may use. All of its 455 KB would never fit into the model's memory.
- **Short helper functions stand between the page and the library,** as in the game of build 3. One of them draws a chart from names and numbers, and one saves the database.
- **Three of them have web addresses in their text:** in comments, in a message for programmers, and in a name that only looks like an address. The test that forbids addresses gets a list of exactly these, and a fingerprint for each library file. Any other file or address fails.
- **"Save as one file" puts the library into the file too,** with its license in a comment at the end. Built: a test opens such a file for each of the four in the locked frame, where nothing can be loaded.

**Mistakes that the checks have to catch**

| Library | Planted mistakes |
|---|---|
| Charts | One bar has the wrong value. A category is missing. The chart stays the same after a new entry. Names and values are mixed up. The axis doesn't start at zero, so a small difference looks huge |
| Tables | An edit is lost when the page is opened again. The sum ignores an edit. 10 stands before 9. Words are accepted as an amount. A filter leaves the sum of all rows |
| A database | Everything is lost when the page is opened again. A name such as O'Brien breaks it. Deleting one entry deletes all. Opening the page twice adds everything twice. A sum counts another group |
| 2D games | Things fly off the field. A hit does nothing. One hit counts many times. The game is faster on a faster screen. A restart keeps the old things |

**In this order**

1. **First, measure whether the model can use them at all.** Five typical requests for each library, with the short page of commands, three tries each, on the target laptop. The same requests run without the library too. A library that doesn't help is dropped before anything else is built for it.
2. Add the library files with their licenses, fingerprints, and the test for addresses. This came first, because step 1 needs them.
3. Write the helper functions, the kinds of checks, and the planted mistakes.
4. Let the Manager suggest a library, and the player decide.
5. Try five fresh requests for each library on the target laptop.

**What step 1 decides, written down before the first answer**

`python -m benchmark libraries` makes 120 changes: 4 libraries, 5 requests, 3 tries, with the library and without it. Both ways start from a page that looks and works the same, and get the same request, checks, and number of tries. **A library stays only if all three are true:**

- It gets **at least 4 more of its 15 tries right** than the same requests without it. With so few tries, a difference of two or three can be luck.
- At least **9 of 15** are right. Step 5 wants 4 of 5, and the helper functions of step 3 can't make up for more than that.
- **No more pages are wrong but passed** than without it.

**Added after 4 of the 120 tries: the command skips tries that can't change the decision.** At the laptop's pace, all of them would take about 17 hours. The rule, the requests, the checks, and the number of fixes stayed as they were. Before every try, the command looks at the best and the worst case for that library:

- **Dropped for certain:** even if every missing try with the library is right, and every one without it is wrong but passed, the library still misses a part of the rule.
- **Stays for certain:** even if every missing try with the library is wrong but passed, and every one without it is right, all three parts are still true.

Whatever the missing tries would bring lies between these two, so skipping them can't change a decision. It only costs exact numbers: for a library that was stopped early, the report says how many tries were made and skipped, and why the decision was certain.

**The order changed after 14 tries: first every try with a library, then every one without it.** Before, the two took turns. The results of these 14 were known by then: with a library, 1 of 7 was right, and without one, 0 of 7. Seven tries with a library that aren't right are enough to drop it, and then the ones without it don't matter. So this takes about half the time if libraries fail, and it only saves little if they stay. It can't change a decision either:

- **A try is the same at any place in the order.** What the AI reads, its seeds, and the entries in the checks depend only on the request, the way, and the number of the run. A test makes the same tries in two orders and compares them.
- **Skipping is only allowed when every possible end gives the same decision.** So whichever tries come first, a library that is settled early gets the decision that all 30 tries would have given it.

**One mistake in the measurement, corrected while it ran:** if a game doesn't draw a part that the request names, the app tells the agent how to draw it. On the page with Kontra, it gave the advice for the page without it, `box('apple', ...)`, and that function doesn't exist there. This came up in a try on the development computer, before any result of the laptop for a game was known there. Now the advice fits the page. Tries with Kontra from before would not have counted, whatever came out, but the laptop had not finished any when it switched to the corrected commit, 837c25a. So nothing was made twice. All others stay, because their pages never get another text than before.

What limits this measurement:

- The requests, the short pages, and the checks come from the same hand, so they can suit the libraries better than a stranger's would. That is what the fresh requests are for.
- For each request, the agent sees one check that was written for it. In the app, the Manager has to pick a kind of check, and can pick a wrong one. So the app will do worse than these numbers.
- For games, the two starting pages differ: one draws with Kontra already. A game that doesn't use it yet would need a rewrite first, and nobody would ask for that.
- Two of the five requests for the database want SQL itself. Without the library, they are almost impossible, so they count for it from the start. The other three could go either way.

The five fresh requests for each library are in [FRESH.md](benchmark/web/libraries/FRESH.md). They were written before the first answer, and nothing else uses them.

**If no library stays**

Written in January 2027, after 14 of the 120 tries. With a library, 1 of 7 was right by then, and 0 of 7 without one. The model had copied the example in the short page instead of fitting it to the request: it drew stars in place of apples, and one bar for each expense in place of a sum for each month. Nothing of this is built, and it isn't decided yet.

*One way: phase 6 ends without a library, and says so.*

- The four libraries, their short pages, and their license notes leave the app. The result of the measurement stays in this spec.
- What works without them stays: no wish gets lost anymore, the gaps in the checks are closed, and the checks can read charts and tables that are drawn with plain code.
- The way to put a file into a page leaves too, unless phase 7 needs it.

*The other way: the app writes the code, and the AI only fills in names and numbers.*

- The AI answers with a short form in place of code. For "a bar for each month", that is: bars, one for each month of the date, the sum of the amount. Each blank only takes what the page really has, such as its own fields. The app then puts finished, tested code into the page.
- **This removes wrong code, but not a wrong choice.** One bar for each expense in place of each month would still be possible. If the check came from the same form, a wrong choice would even pass it. So the check has to come from the player's words alone, and the player reads the choice as a sentence before it is built: "Bars: the sum of the amount, for each month."
- **It can only do what the form has.** A wish that doesn't fit has to get a plain no, and not the nearest chart.
- It is for charts and tables. For a database, no beginner asks by name, and the app's pages save their entries already. A game needs rules of its own, and that is phase 9.

**Recommended: both, one after the other.** Phase 6 ends without a library and gets merged. The form becomes the first step of phase 7, because the chart tool and the data cleaner need it there anyway.

**The plan for phase 7 would have to change then.** It also gives the AI a short page of commands, for `data.js`, and that is exactly what failed here. So the AI would fill in a form there too, in place of calling commands.

**The rule for the form, written down before any of it exists:** charts and tables are measured and decided separately. Each one gets 10 requests: its five in FRESH.md, and five more that are written down before the form is built. Each request gets three tries on the target laptop, the whole way from the wish to the page. It stays only if both are true:

- At least **24 of 30** tries are right.
- At most **2 of 30** are wrong but passed.

A wish that the form can't do counts as not right, even if the app says so plainly.

There is only one such attempt. It is already the second one for the same goal, and with enough attempts, luck alone would pass one. If it fails, the app offers no charts or tables beyond what the AI writes itself, and says so.

**Done when**

- [ ] Each library works without an internet connection, in the locked frame and in the saved file
- [ ] Each one has its own kinds of checks, and they catch all 5 planted mistakes and accept a right page
- [ ] The test that forbids internet addresses still passes, and nothing but the listed library files is an exception
- [ ] For each one, at least 4 of 5 fresh requests work on the target laptop. A library that misses this is left out
- [ ] A page with the biggest library opens within 2 seconds on the target laptop

**Three ways this can fail**

- **The model knows an older version of a library.** It then writes commands that don't exist anymore. That is why the short page and the helper functions come first, and why step 1 measures it.
- **The short page takes the room that the project needs.** It may have at most 400 words for each library, and only one library goes to the model at a time.
- **Two libraries in one project.** That isn't part of this phase. A project has at most one.

### Phase 7: Starting points for data

**Goal:** three starting points, made like the ones in build 3: one that cleans a CSV file, a spreadsheet, and a chart tool.

Planned in January 2027, as text only. Nothing is built before phase 6 is merged.

**What speaks against it**

None of the three starting points of build 3 reached its goal of 4 of 5 requests in the second round, and in both rounds together, 11 of 30 worked. Three more of the same kind would probably miss it too. Only the one with the smallest script did well:

| Starting point | Script | Worked, both rounds |
|---|---|---|
| Website | 1 KB | 7 of 10 |
| Game | 3 KB | 2 of 10 |
| Bank file | 5 KB | 2 of 10 |

Three pages prove nothing about size, because they also differ in everything else, and many misses came from a wrong check. But a page that reads CSV files and works out formulas would be bigger than all of them. So this phase does two things differently:

1. **The hard part is finished code that the AI never sees.** Reading a file, working out a formula, and finding duplicates go into one file of our own, `data.js`. It works like the libraries of phase 6: one line in the page, a fingerprint, and a short page of commands. What the AI reads and changes stays at 2 KB or less.
2. **It is measured before the rest is built.** The page, the checks, and five requests come first, and then the laptop. Only a starting point that passes gets its kinds of checks for the Manager, its place in the office, and its guide.

**The three starting points**

| | Works on the first day | What people will ask for |
|---|---|---|
| Data cleaner | Opens a CSV file, shows the first 100 rows, and lists what it found: rows that are there twice, empty cells, and text in a column of numbers. One button removes the duplicates, and another one takes that back | Fill empty cells with a value, write names the same way, split a column in two, keep only rows with a certain value, sort by a column |
| Spreadsheet | 10 columns and 30 rows, with numbers, text, and formulas such as `=A1*2` and `=SUM(A1:A5)`. It is saved on the computer | One more function, a sum below a column, colors for values above a limit, money with two decimals, a button for a new row |
| Chart tool | Opens a CSV file, and shows one column as bars for each value of another one | Lines or a pie in place of bars, a filter, an average in place of a sum, only the 5 biggest, a title of its own |

**What is in `data.js`**

- **Reading and writing CSV:** commas, semicolons, and tabs, quotes with commas and line breaks in them, the invisible mark that Excel puts at the start, and both kinds of line ends. A file that was read and written again has the same cells.
- **Cells stay text until someone asks for a number.** Otherwise, the zip code 02914 becomes 2914, and nobody notices. `1,234.50` and `$12` are numbers, and `12 apples` isn't one.
- **Finding problems:** duplicates, empty cells, and columns with mixed types. It only reports them.
- **Formulas:** numbers, cells, ranges, `+ - * /`, brackets, comparisons, and SUM, AVERAGE, MIN, MAX, COUNT, and IF. It reads the formula itself and never runs it as code. Cells that need each other in a circle show an error, and so does a division by zero.
- **Grouping and adding up,** without the error that turns 0.1 + 0.2 into 0.30000000000000004.

All of it has its own tests, which need no AI and no browser page.

**What each one has to keep**

- **The player's file never changes.** The page works on a copy, and every change can be taken back.
- **Nothing is fixed silently.** The page says how many rows a click changed.
- **The file stays on the computer.** It is opened inside the locked frame, like the bank file.
- **A limit that the page says itself:** 10,000 rows or 2 MB to begin with, whichever comes first. The app can save 5 MB for a page. Above the limit, the page says so plainly and keeps what it has. Whether the laptop is quick enough with that many rows gets measured, and if it isn't, the limit gets smaller.

**Getting the cleaned file out:** the locked frame allows no downloads, and that stays. The page that "Save as one file" makes is outside the frame, so a download works there. Inside the app, a button outside the frame saves what the page has sent, under a name that the app chooses. The app already takes the page's saved data that way. If that needs a looser rule after all, there is a text box to copy the file from instead.

**If a library of phase 6 doesn't stay**

- Without Chart.js, the chart tool draws its bars with plain elements, and lines and pies leave the list of requests.
- Without Tabulator, the tables are plain ones. The spreadsheet doesn't use it in any case, because its formulas need their own cells.

**Mistakes that the checks have to catch**

| Starting point | Planted mistakes |
|---|---|
| Data cleaner | A row that differs in one cell is removed as a duplicate. 02914 loses its zero. A comma in quotes splits a cell. The page says that 3 rows were removed, but there were only 2. Taking it back brings the rows back in another order |
| Spreadsheet | A formula keeps its old value after a cell changes. A sum leaves out the last cell of its range. 2+3*4 is 20. A circle of cells stops the page. Formulas come back as plain numbers after the page is opened again |
| Chart tool | A group is missing. Two groups with different capital letters are mixed up. The filter changes the list, but not the chart. An average counts empty cells as zero. The old chart stays when another file is opened |

Like the checks for the bank file, each one makes its own small file with new values every time and works out the right answer itself. So a page can't pass by showing the expected words.

**In this order**

1. Write `data.js` with its tests, then the three pages with their checks and planted mistakes.
2. Write down five typical requests and five fresh ones for each, with hidden checks, before the AI answers any of them. Try every typical one with a scripted right answer and with a planted mistake, like the library test. The fresh ones stay apart.
3. **Measure the typical ones on the target laptop,** once each, with a check written for the request. This asks only one thing: can the AI change this page at all? At the laptop's pace, 15 tries take about two hours.
4. Build the kinds of checks for the Manager and its suggestions, but only for the ones that passed.
5. **Measure the fresh ones,** once each, the whole way from the wish to the page, as a player would. This result counts, whatever it says.

**What decides, written down before the first answer**

- After step 3, a starting point goes on only if **at least 4 of 5** typical requests work. This is the easy way, with a check that fits. What fails here can't get better when the Manager picks the check.
- After step 5, **at least 4 of 5** fresh requests have to work, and **none** may be wrong but passed. That is stricter than the roadmap, on purpose. Otherwise, the app says how often changes worked, as it does for the ones of build 3, and promises nothing more.
- If none passes step 3, the phase ends there. `data.js` and its tests stay for phase 8, and the report says so.

With 5 tries, luck plays a big part: if 7 of 10 such requests work in truth, about half of all rounds still show 4 of 5 or more. So 4 of 5 is a reason to offer it, and no proof of 80%.

**Done when**

- [ ] `data.js` passes its tests, and a file that is read and written again has the same cells, for at least 20 made-up files with quotes, semicolons, line breaks, and empty cells
- [ ] Each starting point passes its own checks, and they catch all 5 planted mistakes and accept a right page
- [ ] For each one, at least 4 of 5 fresh requests work on the target laptop, and none is wrong but passed
- [ ] The largest allowed file opens within 3 seconds on the target laptop
- [ ] For 10 typical ideas about data, written down first, the Manager suggests the right starting point at least 8 times, and the ideas for the bank file still go to the bank file
- [ ] All three work without an internet connection, in the locked frame and in the saved file

**Left out:** Excel files, more than one sheet, sharing with others, and anything that looks for data on the internet.

### Phase 8: Data science with Python

**Goal:** projects with pandas and matplotlib, installed for free on the player's computer, with their own kinds of checks. In a "teach me" mode, an agent explains an idea, and the team then builds a small example of it.

**Done when**

- [ ] The report card has a rating from 10 data science tasks, each tried 3 times

### Phase 9: Starting points for games

**Goal:** three more starting points.

- **Board game:** a board, resources, building, and one simple computer opponent.
- **Strategy on a grid:** turns, cities, units, and one resource.
- **Racing game:** 2D, seen from above.

**Done when**

- [ ] For each one, at least 4 of 5 typical requests work on the target laptop
- [ ] A computer opponent plays a full game

### Phase 10: A model trained on our own results

**Goal:** a model that no longer makes the mistakes this app has seen most.

- It starts from `qwen3.5:4b`, or from whichever model is the default by then, and learns small additions to it (a LoRA). That is free on Kaggle's graphics cards, with Unsloth.
- It learns from the wrong answers that projects have kept since build 1, each with the version that passed.
- Training data comes only from sources whose license allows it. Answers from Claude or OpenAI models are never used.
- The log can hold what a player typed into their project, and training happens on someone else's computer. So nothing is sent unless the player has looked at it and agreed.

**Done when**

- [ ] At least 20 tasks were set aside before training and never trained on
- [ ] The new model passes more of them than the one it started from
- [ ] Nothing that passed before fails now

### Phase 11: Modules for bigger projects

**Goal:** projects that are too big for the AI to see at once. A project becomes modules with fixed connections between them, and the AI changes one module at a time.

**Done when**

- [ ] A project with 30 or more steps is finished on the target laptop

### Phase 12: Easy setup

**Goal:** a download that starts with a double-click. Python, Git, and Ollama are included, and nothing has to be installed. It meets the must-have R1, which no other phase covers.

- The package is one folder. It also runs from a USB stick.
- The setup downloads the model (3.3 GB), or takes it from the folder if it is already there.
- A simple chat answers questions that have nothing to do with a project.

**Done when**

- [ ] On a Windows computer without Python, Git, or Ollama, a double-click starts Homegrown, with no terminal commands and no administrator rights
- [ ] The setup recommends one model and says why, shows the size of the download, checks the free disk space first, and goes on after an interruption. If no model fits, it says so and stops. Those are the other boxes of R1
- [ ] A person who has never seen the app gets from the download to their first accepted step without help. The time is written down, and the download of the model is counted separately
- [ ] The same folder runs from a USB stick on a second computer. A test compares the computer before and after. Either nothing is left outside the folder, or the app lists exactly what is
- [ ] With the network off, everything works after the first setup. A test watches every connection of the app and of the programs it starts, Ollama included, and sees only 127.0.0.1. Programs that the AI wrote are not part of that promise
- [ ] The chat can't run code, read or change a project, or use any tool. A test shows that, and that its answers are only shown through `textContent`
- [ ] The full tests pass with the Python and Git from the package, on a computer that has neither

**Limits**

- **Licenses first.** Python, Git, Ollama, and the model are checked before anything is included, and the package has the text of each license. Git is under the GPL, so its source code has to be offered as well.
- **Windows will warn.** It does that for programs from unknown makers, and a certificate usually costs money. So the free version keeps the warning. The download page says so before the download, with checksums, because an app that gets blocked can't say anything. Some computers won't start it at all. Nobody is ever told to turn off protection, or to get around the rules of a school or a company.
- **Size first.** The target laptop has about 13 GB free. The size of the package, unpacked and with the model, is written down here before it is built.
- **A USB stick is slow,** and one in the FAT32 format can't hold a file over 4 GB. The biggest file of `qwen3.5:4b` has 2.6 GB. The time until the first answer is measured from a stick too.
- **Nothing of this is built before phase 11 is done.**

### Three ways this can fail

1. **It grows while nobody uses it.** Each phase does what its boxes say and nothing more.
2. **A library causes more trouble than it saves.** That is why there are at most 5.
3. **The trained model only looks better.** Only the tasks it has never seen count.

**Left out:** strategy games the size of Civilization or Hearts of Iron, 3D games, websites with servers and logins, and training real neural networks. When a request is too big, the report card says so.
