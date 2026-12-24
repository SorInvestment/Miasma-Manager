Add difficulty levels to my quiz.

- In `questions.py`, add a `"level"` key to each question. The first two are `"easy"` and the last one is `"hard"`. Add a function `get_questions(level=None)` that returns only the questions with that level, or all of them if no level is given.
- In `quiz.py`, change `grade(answers)` to `grade(answers, level=None)`. It grades only the questions for that level, in order. It returns text like `2/3 correct`.

Answers should still ignore uppercase, lowercase, and extra spaces around them.
