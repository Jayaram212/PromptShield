'use strict';
for (const button of document.querySelectorAll('.peek')) {
  const field = document.getElementById(button.getAttribute('aria-controls'));
  const label = field.labels[0].textContent.toLowerCase();
  button.hidden = false;
  button.addEventListener('click', () => {
    const visible = field.type === 'password';
    field.type = visible ? 'text' : 'password';
    button.setAttribute('aria-label', (visible ? 'Hide ' : 'Show ') + label);
    button.classList.toggle('shown', visible);
  });
}
const form = document.querySelector('form');
if (form) {
  const submit = form.querySelector('[type=submit]');
  const confirmField = form.elements.namedItem('confirm');
  if (confirmField) {
    form.addEventListener('input', () => {
      const matches = confirmField.value === form.elements.password.value;
      confirmField.setCustomValidity(matches ? '' : 'Your passwords must match.');
    });
  }
  form.addEventListener('submit', () => { submit.disabled = true; });
  window.addEventListener('pageshow', event => {
    submit.disabled = false;
    if (event.persisted) form.reset();
  });
}
