# Benchmark results

Measured on a 16 GB laptop with no GPU, running Ollama 0.40.26 on Windows, in December 2026. Each model answered 20 tasks 5 times. Every score is one attempt with no error feedback.

**Decision: continue to phase 2 with `qwen3.5:4b` as the default model.** It passed 83 of 100, and the spec asks for at least 60.

| Model | All tasks | Coding only | Typical answer | Tasks passed all 5 times |
|---|---|---|---|---|
| **`qwen3.5:4b`** | **83 of 100** | **63 of 80 (79%)** | 26 seconds | 16 of 20 |
| `qwen2.5-coder:7b` | 76 of 100 | 56 of 80 (70%) | 33 seconds | 13 of 20 |
| `granite4:tiny-h` | 71 of 100 | 51 of 80 (64%) | 11 seconds | 13 of 20 |

"Typical answer" is the median of passes 2 to 5. Pass 1 was a separate, slower run, so its times are left out.

## Report card

Reliable is 80% or higher, Shaky is 50 to 79%, and Not recommended is below 50%.

| Task type | `qwen3.5:4b` | `qwen2.5-coder:7b` | `granite4:tiny-h` |
|---|---|---|---|
| Write a function | 75%, Shaky | 55%, Shaky | 75%, Shaky |
| Fix a bug | 75%, Shaky | 100%, Reliable | 75%, Shaky |
| Build a small script | 90%, Reliable | 65%, Shaky | 55%, Shaky |
| Edit across two files | 75%, Shaky | 60%, Shaky | 50%, Shaky |
| Turn an idea into a plan | 100%, Reliable | 100%, Reliable | 100%, Reliable |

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

## What this means for the app

- **Trying again is not enough.** Models mostly fail the same task the same way every time. They need to see the error, which is what the retry mode measures.
- **An agent's word is not proof.** In an earlier test, `granite4:tiny-h` said it had added the `quiz_levels` function when it had not. The Reviewer goes by tests for this reason.
- **Unusual cases need their own tests.** Empty lists, ties, and numbers below zero caused many of the failures.

## Limits

- 4 tasks per type is a small sample, and 5 runs of one task are not 5 independent results. The 100% for fixing bugs comes down to one task, `cold_weather`.
- Every model passed every planning task, and the plan check only looks at structure. Coding only is the fairer score.
- Memory use, tokens per second, and retry results are not included yet.
