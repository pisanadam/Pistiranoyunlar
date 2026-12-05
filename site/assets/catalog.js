const filters = document.querySelector('.filters');
const games = Array.from(document.querySelectorAll('.game'));
const resultCount = document.querySelector('#result-count');

filters.hidden = false;
filters.addEventListener('click', (event) => {
  const selected = event.target.closest('button[data-filter]');
  if (!selected) return;

  for (const button of filters.querySelectorAll('button')) {
    button.setAttribute('aria-pressed', String(button === selected));
  }

  const format = selected.dataset.filter;
  let visible = 0;
  for (const game of games) {
    const matches = format === game.dataset.format || (format === 'apk' && game.hasAttribute('data-android'));
    game.hidden = format !== 'all' && !matches;
    if (!game.hidden) visible += 1;
  }

  resultCount.textContent = `${visible} sonuç gösteriliyor.`;
});
