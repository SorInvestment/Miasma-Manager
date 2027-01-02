# Fresh requests for the libraries

Five for each library, for step 5 of phase 6. They were written in January 2027, before the AI had answered a single request with a library.

**Don't use them for anything else before step 5.** Not for the short pages of commands, not for the helper functions, and not for the checks. Otherwise, the result of step 5 says nothing.

Each one starts from the same page as the requests in `benchmark/libraries.py`.

## Charts

| Name | What the person asks for |
|---|---|
| `chart-weekday` | A bar chart shows how much was spent on each day of the week, from Monday to Sunday. Each bar has the name of its day. |
| `chart-count` | A ring shows how many expenses each category has. Next to each name stands the number, such as Food 3. |
| `chart-two` | A bar chart shows two bars for each category: what was spent in this month, and what was spent in the month before. |
| `chart-limit` | A line chart shows what was spent on each day, in the order of the dates. A second, flat line shows the budget of $50 a day. |
| `chart-biggest` | A bar chart shows the five biggest expenses, the biggest one first. Each bar has the category and the date of its expense. |

## Tables

| Name | What the person asks for |
|---|---|
| `table-groups` | Below the totals, a table shows all expenses in groups, one for each category. The title of each group says how many expenses are in it and how much they cost together. |
| `table-category` | A table shows all expenses. A person can choose another category for an expense right in the table. The totals change too. |
| `table-dates` | A table shows all expenses. Above it are two fields called From and To, and the table shows only the expenses from these days and the days between them. |
| `table-ticked` | A table shows all expenses, each with a box to tick. A button called Delete ticked deletes every expense that is ticked. |
| `table-running` | A table shows all expenses, the oldest first. Its last column is called So far, and shows how much was spent up to and including that expense. |

## A database

| Name | What the person asks for |
|---|---|
| `sql-saved` | There is a field called Question, where a person types a question in SQL about the table expenses, and a button called Keep. Every question that was kept stays in a list, also after the page is opened again, and a click on it shows its answer. |
| `sql-mistake` | There is a field called Question for SQL about the table expenses, and a button called Ask. If the question has a mistake, the page says what is wrong with it, and the next right question works. |
| `sql-biggest` | The page shows the most expensive expense of each category, with its date. A category without any expenses isn't shown. |
| `sql-difference` | For each month, the page shows how much was spent, and how much more or less that is than in the month before. |
| `sql-shops` | There is a second form for shops, with the fields Shop and Category. The page shows for each shop how much was spent in its category. Shops are still there when the page is opened again. |

## Games

| Name | What the person asks for |
|---|---|
| `field-bricks` | There are 10 bricks at the top, called brick 1 to brick 10, and a ball that bounces off the walls and off the player. A brick that the ball hits is gone, and the page shows Points: 1. |
| `field-follow` | A part called ghost follows the player, a little slower than the player moves. When it touches the player, the page shows one life less, such as Lives: 2, and the ghost starts again at the top. |
| `field-walls` | There are three walls, called wall 1 to wall 3, and the player can't go through them. |
| `field-two` | There is a second player, called player 2, who moves with W, A, S, and D. When both touch each other, the page shows Caught! |
| `field-time` | A part called star appears somewhere on the field. When the player touches it, the page shows one point more, and the star appears somewhere else. After 20 seconds, the game stops, and the page shows Time is up. |
