# Benchmark results

Measured on a 16 GB laptop with no GPU, running Ollama 0.40.26 on Windows, in December 2026. Each model answered 20 tasks 5 times. Unless it says otherwise, a score is one attempt with no error feedback.

**Decision: continue to phase 2 with `qwen3.5:4b` as the default model.** With up to 3 fixes, which is how the app works, 75 of its 80 coding answers passed in the last run, and 76 in the one before. At the first try, 63 do. Counting the planning tasks too, 83 of 100 pass at the first try, and the spec asks for at least 60.

| Model | All tasks | Coding only | Typical answer | Tasks passed all 5 times |
|---|---|---|---|---|
| **`qwen3.5:4b`** | **83 of 100** | **63 of 80 (79%)** | 26 seconds | 16 of 20 |
| `qwen2.5-coder:7b` | 76 of 100 | 56 of 80 (70%) | 33 seconds | 13 of 20 |
| `granite4:tiny-h` | 71 of 100 | 51 of 80 (64%) | 11 seconds | 13 of 20 |

"Typical answer" is the median of passes 2 to 5. Pass 1 was a separate, slower run, so its times are left out.

## Newer results, January 2027

Measured on the same laptop, with more cases in the practice tests and one newer model. The other two models were not tested again, so their scores with fixes, further down, are from the older practice tests.

| Model | Coding, first try | Coding, up to 3 fixes | Wrongly marked done | All tasks, first try | Memory |
|---|---|---|---|---|---|
| **`qwen3.5:4b`** | 63 of 80 (79%) | **76 of 80 (95%)** | 0 | 83 of 100 | 3.1 GB |
| `nemotron-3.5-bolt:e2b` | 68 of 80 (85%) | 71 of 80 (89%) | 2 | 87 of 100 | 4.2 GB |

The test with fixes ran once more for `qwen3.5:4b` at the end of build 2, on the same laptop with nothing else running:

| Run | First try | Up to 3 fixes | Fixed | Right answers broken | Wrongly marked done | Median extra time | Still wrong |
|---|---|---|---|---|---|---|---|
| The one above | 63 of 80 | 76 of 80 (95%) | 13 | 0 | 0 | not noted | `format_duration` 4 times |
| At the end of build 2 | 63 of 80 | **75 of 80 (94%)** | 12 | 0 | 0 | 74 s | `format_duration` 4 times, `word_count` once |

By type, the last run got 80% of the functions right, 100% of the bug fixes, 95% of the small scripts, and 100% of the edits across two files. The goal was 76, so it was missed by one. The errors shown to the model say how many seconds the tests took, so the question is a little different in every run. That probably explains the one answer, but it isn't proven.

- **The practice tests made the difference.** With the older ones, `qwen3.5:4b` got to 73 of 80, and 3 wrong answers were marked as done. All 3 were `low_stock`, where the case with an empty list was missing. All 4 `format_duration` failures are caught by the practice tests.
- **The newer model is better at the first try, but worse at fixing.** Both leads rest on 2 or 3 tasks, and 5 runs of one task are not 5 independent results.
- **Both wrongly marked answers** were `guessing_game` with two wrong inputs in a row. The practice tests have that case now, so the next run is not fully comparable.
- **The graphics chip didn't help.** On an Intel Iris Xe, the same 5 tasks took 110 seconds at 11.1 tokens per second, and 102 seconds at 11.6 on the processor. Both got 4 of 5 right. The app stays on the processor.

## Report card

Reliable is 80% or higher, Shaky is 50 to 79%, and Not recommended is below 50%.

| Task type | `qwen3.5:4b` | `qwen2.5-coder:7b` | `granite4:tiny-h` |
|---|---|---|---|
| Write a function | 75%, Shaky | 55%, Shaky | 75%, Shaky |
| Fix a bug | 75%, Shaky | 100%, Reliable | 75%, Shaky |
| Build a small script | 90%, Reliable | 65%, Shaky | 55%, Shaky |
| Edit across two files | 75%, Shaky | 60%, Shaky | 50%, Shaky |
| Turn an idea into a plan | 100%, Reliable | 100%, Reliable | 100%, Reliable |
| Change a web page | 47%, Not recommended | Not measured yet | Not measured yet |

The last row is measured differently: 10 changes to two small pages, 3 tries each, with the app's own engine, up to 3 answers, and up to 3 fixes. The rating comes from the development computer, because the laptop did only one try of each. It was 67%, Shaky, until January 2027, when a mistake in the scoring was found:

| Computer | Tries | Right | Wrong, but marked as done | Stuck |
|---|---|---|---|---|
| Development computer, as first scored | 30 | 20 | 5 | 5 |
| Development computer, as in New York | 30 | **14** | **11** | 5 |
| Laptop | 10 | 5 | 5 | 0 |

**Why the score changed:** that computer runs on London time. In JavaScript, `new Date('2026-01-05')` is midnight in London, so in America it is still the day before. Six pages moved a task by a day or refused a date wrongly because of that, and counted as right. The benchmark now judges every page as in New York, late in the evening, where such a mistake shows. All saved pages were judged again. The set that decided about best of 3 stays the same.

On the laptop, half of the changes were wrong although the app said they were done. So look at every change to a page yourself before you keep it. [SPEC.md](../SPEC.md) has the details under build 2.

## Starting points and a fifth set, January 2027

`qwen3.5:4b` on the laptop, one run, at commit 60a36dd. For the three starting points, the Manager made the steps and picked the checks itself, as in the app. The goal is at least 4 of 5 for each, and **none reached it**.

| Starting point | Right, as first scored | Right, with the corrected check | Wrong, but marked as done | Stuck |
|---|---|---|---|---|
| Bank file | 1 of 5 | 1 of 5 | 0 | 4 |
| Website | 3 of 5 | 4 of 5 | 1, then 0 | 1 |
| Game | 2 of 5 | 2 of 5 | 2 | 1 |
| Together | **6 of 15** | **7 of 15** | 3, then 2 | 6 |

**Why there are two scores:** the hidden check for a price list refused a page that says "Haircut at $30, Beard at $15, Coloring at $80." in one sentence. That page is right, so the check was corrected, and the saved pages were judged again. Swapped prices are still refused.

Most of what failed began with the check that the Manager picked, and not with the code. [SPEC.md](../SPEC.md) says under build 3 what changed because of that. These 15 requests led to those changes, so they are no fair test anymore. 15 fresh ones were written down before, as the set `starts2`.

**The second round:** `starts2` on the laptop, one run, at commit e10024b. The median was 189 seconds for each request, with at most 5.2 GB of memory. Again, **none reached 4 of 5**.

| Starting point | Right | Wrong, but marked as done | Stuck |
|---|---|---|---|
| Bank file | 1 of 5 | 0 | 4 |
| Website | 3 of 5 | 2 | 0 |
| Game | 0 of 5 | 4 | 1 |
| Together | **4 of 15** | **6** | 5 |

So what changed after the first round didn't help on fresh requests. In 10 of the 11 misses, the check that the Manager picked didn't test what was asked for. For one game, it looked for a drawn part called "player name", while the two names were missing when the game opened. There is no third round: the app now promises less, and shows these numbers before a project starts.

Both rounds together, with the corrected check: bank file 2 of 10, website 7 of 10, and game 2 of 10.

The fifth set has ten changes to the expense tracker and the to-do list, with checks written by hand:

| Set | Tries | Right | Wrong, but marked as done | Stuck | Median time | Peak memory |
|---|---|---|---|---|---|---|
| Third, with build 2 | 10 | 5 | 5 | 0 | 88 s | 5.5 GB |
| Fifth, with build 3 | 10 | 6 | 2 | 2 | 60 s | 5.4 GB |

Fewer wrong pages were marked as done, but the sets are different and each ran once, so this can't show that the new checks are the reason.

## Where they fail

Passes out of 5. The other 11 tasks were passed every time by every model.

| Task | `qwen3.5:4b` | `qwen2.5-coder:7b` | `granite4:tiny-h` | What went wrong |
|---|---|---|---|---|
| `format_duration` | 0 | 0 | 0 | Mostly `05s` where the task asks for `5s` |
| `cold_weather` | 0 | 5 | 0 | Fixed the crash, but still reported a high of 0 when every temperature was below zero |
| `low_stock` | 0 | 5 | 0 | Got an empty list wrong, or left out the new setting |
| `word_count` | 3 | 0 | 0 | Mostly did not put tied words in alphabetical order |
| `quiz_levels` | 5 | 0 | 0 | Never wrote one of the functions it was asked for |
| `member_discount` | 5 | 2 | 5 | Never added the new argument |
| `top_scores` | 5 | 1 | 5 | Got scores below zero wrong |
| `expenses` | 5 | 4 | 3 | Printed the total first, or added an extra line |
| `guessing_game` | 5 | 4 | 3 | Counted invalid guesses |

## With error feedback, December 2026

Every saved answer to a coding task was checked with practice tests. If one failed, the model saw the errors and got up to 3 fixes. The score still comes from the hidden tests, which it never sees.

| Model | One attempt | Up to 3 fixes | Wrong answers fixed | Right answers broken |
|---|---|---|---|---|
| **`qwen3.5:4b`** | 63 of 80 (79%) | **73 of 80 (91%)** | 10 of 17 | 0 |
| `qwen2.5-coder:7b` | 56 of 80 (70%) | 64 of 80 (80%) | 8 of 24 | 0 |
| `granite4:tiny-h` | 51 of 80 (64%) | 63 of 80 (79%) | 12 of 29 | 0 |

| Task type | `qwen3.5:4b` | `qwen2.5-coder:7b` | `granite4:tiny-h` |
|---|---|---|---|
| Write a function | 75% to 80% | stays at 55% | stays at 75% |
| Fix a bug | 75% to 100% | stays at 100% | 75% to 100% |
| Build a small script | 90% to 100% | stays at 65% | 55% to 85% |
| Edit across two files | 75% to 85% | 60% to 100% | 50% to 55% |

| Task | Fixed | What happened |
|---|---|---|
| `cold_weather` | 10 of 10 | Every one worked on the first fix |
| `member_discount` | 3 of 3 | Every one worked on the first fix |
| `quiz_levels` | 6 of 10 | `qwen2.5-coder:7b` fixed all 5, `granite4:tiny-h` 1 of 5 |
| `word_count` | 6 of 12 | `qwen2.5-coder:7b` fixed none of its 5 |
| `expenses` and `guessing_game` | 2 of 6 | Both fixes came from `granite4:tiny-h` |
| `low_stock` | 2 of 10 | `qwen3.5:4b` fixed 2 of 5. The practice tests had no empty list, so that bug stayed hidden |
| `format_duration` | 1 of 15 | The models saw the error and still got it wrong |
| `top_scores` | 0 of 4 | The practice tests had no score below zero, so the model never saw an error |

## What this means for the app

- **Trying again is not enough.** Models mostly fail the same task the same way every time. With error feedback, they fixed 30 of 70 wrong answers and broke none of the right ones.
- **Three fixes is about right.** 21 of those 30 worked on the first fix, 4 on the second, and 5 on the third.
- **Models can't fix what the tests don't show.** At least 9 wrong answers passed their practice tests, so the model never heard about the bug. Better checks matter, not only a better model.
- **Getting stuck takes time.** With `qwen3.5:4b`, an answer that got fixed took about 45 seconds more. One that used all 3 fixes and still failed took nearly 3 minutes.
- **An agent's word is not proof.** In an earlier test, `granite4:tiny-h` said it had added the `quiz_levels` function when it had not. The Reviewer goes by tests for this reason.
- **Unusual cases need their own tests.** Empty lists, ties, and numbers below zero caused many of the failures.

## Limits

- **No real beginner has tried the app yet.** There was one [simulated beginner test](../SPEC.md#11-beginner-test), in which an AI played a first-time programmer. It is not proof that beginners can use the app.
- 4 tasks per type is a small sample, and 5 runs of one task are not 5 independent results. The 100% for fixing bugs comes down to one task, `cold_weather`.
- Every model passed every planning task, and the plan check only looks at structure. Coding only is the fairer score.
- In a real project, the checks come from the Manager and the player instead of these practice tests, so expect smaller gains.
- Memory use and tokens per second were only measured for the two models of January 2027.
