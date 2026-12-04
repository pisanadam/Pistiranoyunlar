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

  let visible = 0;
  for (const game of games) {
    game.hidden = selected.dataset.filter !== 'all' && game.dataset.format !== selected.dataset.filter;
    if (!game.hidden) visible += 1;
  }

  resultCount.textContent = `${visible} sonuç gösteriliyor.`;
});
