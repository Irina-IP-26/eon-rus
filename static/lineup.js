(() => {
  const form = document.querySelector('.model-filters');
  if (!form) return;
  const cards = [...document.querySelectorAll('.model-card')];
  const chips = [...form.querySelectorAll('[data-filter]')];
  const empty = document.querySelector('.model-empty');
  const reset = form.querySelector('[type="reset"]');
  const selected = {};
  const update = () => {
    let visible = 0;
    cards.forEach(card => {
      const matches = Object.entries(selected).every(([key, value]) => value === 'all' || Number(card.dataset[key]) === Number(value));
      card.hidden = !matches;
      if (matches) visible++;
    });
    chips.forEach(chip => chip.setAttribute('aria-pressed', String(chip.dataset.value === (selected[chip.dataset.filter] || 'all'))));
    empty.hidden = visible !== 0;
    reset.disabled = !Object.values(selected).some(value => value !== 'all');
  };
  form.addEventListener('click', event => {
    const chip = event.target.closest('[data-filter]');
    if (!chip) return;
    selected[chip.dataset.filter] = chip.dataset.value;
    update();
  });
  form.addEventListener('submit', event => event.preventDefault());
  form.addEventListener('reset', () => {
    Object.keys(selected).forEach(key => delete selected[key]);
    update();
  });
  document.querySelector('[data-reset]').addEventListener('click', () => {
    form.reset();
    chips[0].focus();
  });
  update();
})();
