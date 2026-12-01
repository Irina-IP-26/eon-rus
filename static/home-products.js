(() => {
  'use strict';
  const flow = document.querySelector('[data-power-flow]');
  if (flow) {
    const states = {
      grid: ['Сеть доступна', 'Питание дома и заряд аккумуляторов', 'Резерв готов', 'Батареи поддерживают заданный уровень заряда', 'Обычный режим', 'Приборы получают питание от сети', 'Пока электричество есть, система поддерживает готовность резерва. Режим заряда и приоритеты источников задаются при настройке.'],
      outage: ['Сеть отключена', 'Внешнее питание отсутствует', 'Работа от батарей', 'Инвертор питает резервные линии', 'Нужные приборы работают', 'В пределах выбранной мощности и запаса энергии', 'При отключении сети система автоматически поддерживает подключённые к резерву линии. Нагрузки вне этой группы остаются без питания.'],
      restored: ['Сеть вернулась', 'Внешнее питание восстановлено', 'Восстановление запаса', 'Аккумуляторы заряжаются по настройкам системы', 'Питание от сети', 'Дом возвращается к обычному режиму', 'После восстановления электроснабжения система возвращается к сетевому режиму и пополняет запас энергии для следующего отключения.']
    };
    flow.querySelectorAll('[data-mode]').forEach(button => {
      button.addEventListener('click', () => {
        const key = button.dataset.mode;
        const values = states[key];
        flow.querySelectorAll('[data-mode]').forEach(item => item.setAttribute('aria-pressed', String(item === button)));
        flow.querySelectorAll('[data-flow-text]').forEach((item, index) => { item.textContent = values[index]; });
        flow.querySelector('[data-grid-node]').classList.toggle('is-off', key === 'outage');
        flow.querySelector('[data-grid-wire]').classList.toggle('is-off', key === 'outage');
        flow.querySelector('[data-battery-node]').classList.toggle('is-active', key === 'outage');
      });
    });
  }
  const calculator = document.querySelector('[data-runtime-calculator]');
  if (calculator) {
    const watts = calculator.querySelector('[name="load-watts"]');
    const range = calculator.querySelector('[name="load-range"]');
    const output = calculator.querySelector('output');
    const formula = calculator.querySelector('[data-formula]');
    const error = calculator.querySelector('[data-calculator-error]');
    const format = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 1 });
    function update() {
      const load = Number(watts.value);
      if (watts.value.trim() === '' || !Number.isFinite(load) || load < 50 || load > 1000) {
        output.textContent = '—';
        formula.textContent = 'Укажите среднюю суммарную нагрузку.';
        error.textContent = 'Введите значение от 50 до 1000 Вт.';
        watts.setAttribute('aria-invalid', 'true');
        return;
      }
      watts.removeAttribute('aria-invalid');
      error.textContent = '';
      range.value = String(load);
      const energy = Number(calculator.querySelector('[name="battery-energy"]:checked').value);
      const hours = energy * 1000 * 0.85 / load;
      output.textContent = '≈ ' + format.format(hours) + ' ч';
      formula.textContent = format.format(energy) + ' кВт·ч × 1000 × 0,85 ÷ ' + format.format(load) + ' Вт';
    }
    calculator.addEventListener('submit', event => event.preventDefault());
    watts.addEventListener('input', update);
    range.addEventListener('input', () => { watts.value = range.value; update(); });
    calculator.querySelectorAll('[name="battery-energy"]').forEach(input => input.addEventListener('change', update));
    update();
  }
})();
