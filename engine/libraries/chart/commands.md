The page already loads Chart.js. Never load it again. This is how you draw a chart with it.

index.html needs a drawing area inside an element with a height:

<div style="height: 300px"><canvas id="chart"></canvas></div>

script.js needs a variable near the top, and a function that draws the chart. Call that function in show(), so that the chart is always up to date.

let chart;

function showChart() {
  const names = ['Milk', 'Bread', 'Eggs'];
  const numbers = [2.5, 4, 3];
  chart?.destroy(); // Without this, drawing it again fails.
  chart = new Chart(find('chart'), {
    type: 'bar',
    data: { labels: names, datasets: [{ label: 'Price', data: numbers, backgroundColor: '#3a5bd9' }] },
    options: { animation: false, maintainAspectRatio: false, scales: { y: { beginAtZero: true } } },
  });
}

- type is 'bar', 'line', 'pie', or 'doughnut'.
- labels and data are two lists of the same length, in the same order. Work them out from the entries every time.
- A line goes through its points in the order of the lists, so sort them first. It also takes borderColor: '#3a5bd9'.
- 'pie' and 'doughnut' have no scales: leave out scales. Their backgroundColor is a list with one color for each slice, such as ['#3a5bd9', '#ffd166', '#06d6a0', '#ef476f'].
- The names of the slices stand above the chart. They come from labels, so a label can also say more, such as `${name} ${percent}%`.
- data takes the plain numbers. Chart.js works out the size of each bar or slice itself.
- Bars that lie on their side: options: { indexAxis: 'y', ... }.
- Leave out names that have no entries, unless the task says something else.
